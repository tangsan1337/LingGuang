# Copyright (c) 2026-present, TangSan
# SPDX-License-Identifier: MIT

"""Public voice connection implementation.

The connection composes the three independent voice layers:

- :class:`xuanqiao.voice.gateway.VoiceGateway` (control plane / DAVE signalling)
- :class:`xuanqiao.voice.media.VoiceMedia` (UDP, RTP, transport + DAVE media)
- :class:`xuanqiao.voice.audio.AudioPlayer` / ``AudioReceiver`` (audio engine)

It implements the framework's :class:`xuanqiao.api.voice.VoiceConnection`
interface, so it can be used through ``bot.voice.connect_to(...)`` or the
convenience ``bot.voice.connect(...)`` method.
"""

from __future__ import annotations

__all__: tuple[str, ...] = ("VoiceConnectionImpl",)

import asyncio
import contextlib
import logging
import typing

from xuanqiao import snowflakes
from xuanqiao.api import voice as voice_api
from xuanqiao.voice import audio
from xuanqiao.voice import dave
from xuanqiao.voice import encryption as encryption_module
from xuanqiao.voice import errors
from xuanqiao.voice import events as voice_events
from xuanqiao.voice import media as media_module
from xuanqiao.voice.gateway import VoiceGateway
from xuanqiao.voice.gateway import VoiceSessionDescription

if typing.TYPE_CHECKING:
    from typing import Self

    from xuanqiao import channels
    from xuanqiao import traits
    from xuanqiao.events import voice_events as gateway_voice_events
    from xuanqiao.voice.audio import sources

_LOGGER: typing.Final[logging.Logger] = logging.getLogger("xuanqiao.voice.connection")

_RECONNECT_ATTEMPTS = 3
_RECONNECT_DELAY = 2.0


class VoiceConnectionImpl(voice_api.VoiceConnection):
    """A fully featured Discord voice connection."""

    __slots__ = (
        "_app",
        "_channel_id",
        "_closed",
        "_closed_future",
        "_connected",
        "_dave_config",
        "_disconnecting",
        "_enable_dave",
        "_endpoint",
        "_gateway",
        "_guild_id",
        "_media",
        "_on_close",
        "_owner",
        "_player",
        "_receiver",
        "_reconnect_lock",
        "_reconnect_task",
        "_resume_allowed",
        "_session_id",
        "_shard_id",
        "_ssl",
        "_timeout",
        "_token",
        "_user_id",
    )

    def __init__(self) -> None:
        self._app: traits.GatewayBotAware | None = None
        self._channel_id = snowflakes.Snowflake(0)
        self._guild_id = snowflakes.Snowflake(0)
        self._shard_id = 0
        self._owner: voice_api.VoiceComponent | None = None
        self._on_close: typing.Callable[[Self], typing.Awaitable[None]] | None = None
        self._gateway: VoiceGateway | None = None
        self._media: media_module.VoiceMedia | None = None
        self._player: audio.AudioPlayer | None = None
        self._receiver = audio.AudioReceiver()
        self._connected = asyncio.Event()
        self._closed_future: asyncio.Future[None] | None = None
        self._closed = False
        self._disconnecting = False
        self._reconnect_lock = asyncio.Lock()
        self._reconnect_task: asyncio.Task[None] | None = None
        self._resume_allowed = True
        self._dave_config = dave.DaveConfig()
        self._enable_dave = True
        self._timeout = 15.0
        self._ssl: bool | None = None
        self._endpoint = ""
        self._token = ""
        self._session_id = ""
        self._user_id = 0

    # ------------------------------------------------------------------
    # Construction / handshake
    # ------------------------------------------------------------------
    @classmethod
    async def initialize(
        cls,
        channel_id: snowflakes.Snowflake,
        endpoint: str,
        guild_id: snowflakes.Snowflake,
        on_close: typing.Callable[[Self], typing.Awaitable[None]],
        owner: voice_api.VoiceComponent,
        session_id: str,
        shard_id: int,
        token: str,
        user_id: snowflakes.Snowflake,
        **kwargs: object,
    ) -> Self:
        """Create and connect a voice connection."""
        self = cls()
        self._closed_future = asyncio.get_running_loop().create_future()
        self._channel_id = snowflakes.Snowflake(channel_id)
        self._guild_id = snowflakes.Snowflake(guild_id)
        self._shard_id = shard_id
        self._owner = owner
        self._on_close = on_close
        self._session_id = session_id
        self._token = token
        self._user_id = int(user_id)
        self._endpoint = endpoint

        app = kwargs.get("app")
        if app is not None:
            self._app = typing.cast("traits.GatewayBotAware", app)
        dave_config = kwargs.get("dave_config")
        if isinstance(dave_config, dave.DaveConfig):
            self._dave_config = dave_config
        enable_dave = kwargs.get("enable_dave")
        if isinstance(enable_dave, bool):
            self._enable_dave = enable_dave
        timeout = kwargs.get("timeout")
        if isinstance(timeout, (int, float)):
            self._timeout = float(timeout)
        ssl = kwargs.get("ssl")
        if isinstance(ssl, bool):
            self._ssl = ssl

        try:
            await self._connect()
        except Exception:
            await self._teardown()
            raise
        return self

    async def _connect(self) -> None:
        gateway = VoiceGateway(
            guild_id=int(self._guild_id),
            channel_id=int(self._channel_id),
            user_id=self._user_id,
            session_id=self._session_id,
            token=self._token,
            endpoint=self._endpoint,
            dave_config=self._dave_config,
            enable_dave=self._enable_dave,
            ssl=self._ssl,
        )
        gateway.on_speaking = self._on_gateway_speaking
        gateway.on_clients_connect = self._on_clients_connect
        gateway.on_clients_disconnect = self._on_clients_disconnect
        gateway.on_dave_state = self._on_dave_state
        gateway.on_closed = self._on_gateway_closed
        self._gateway = gateway

        ready = await gateway.connect(timeout=self._timeout)
        media = media_module.VoiceMedia(ssrc=ready.ssrc)
        self._media = media
        address, port = await media.open(ready.ip, ready.port, timeout=min(self._timeout, 5.0))
        mode = encryption_module.negotiate_mode(ready.modes)
        await gateway.select_protocol(address, port, mode.value)
        description = await gateway.wait_for_session_description(timeout=self._timeout)
        self._install_media_from_description(media, description)
        media.start_receive(self._on_audio, on_error=self._on_media_error)

        self._player = audio.AudioPlayer(media.send_audio, on_speaking=self._set_speaking)
        self._resume_allowed = True
        self._connected.set()
        _LOGGER.debug(
            "voice connection ready for guild %s channel %s (ssrc=%s, mode=%s, dave=%s)",
            self._guild_id,
            self._channel_id,
            ready.ssrc,
            description.mode,
            description.dave_protocol_version,
        )
        self._dispatch(
            voice_events.VoiceReadyEvent(
                app=self._app,
                guild_id=self._guild_id,
                channel_id=self._channel_id,
                ssrc=ready.ssrc,
                mode=description.mode,
                dave_protocol_version=description.dave_protocol_version,
            )
            if self._app is not None
            else None
        )

    def _install_media_from_description(
        self, media: media_module.VoiceMedia, description: VoiceSessionDescription
    ) -> None:
        mode = encryption_module.EncryptionMode.from_string(description.mode)
        media.configure_encryption(mode, description.secret_key)
        gateway = self._gateway
        media.bind_dave(
            gateway.dave if gateway is not None else None,
            protocol_version=description.dave_protocol_version,
            downgraded=description.dave_protocol_version == 0,
        )

    # ------------------------------------------------------------------
    # VoiceConnection interface
    # ------------------------------------------------------------------
    @property
    def channel_id(self) -> snowflakes.Snowflake:
        return self._channel_id

    @property
    def guild_id(self) -> snowflakes.Snowflake:
        return self._guild_id

    @property
    def is_alive(self) -> bool:
        return self._connected.is_set() and not self._closed

    @property
    def shard_id(self) -> int:
        return self._shard_id

    @property
    def owner(self) -> voice_api.VoiceComponent:
        assert self._owner is not None
        return self._owner

    async def disconnect(self) -> None:
        """Disconnect from voice and release all resources."""
        if self._closed:
            return
        self._disconnecting = True
        await self._teardown()
        if self._closed_future is not None and not self._closed_future.done():
            self._closed_future.set_result(None)
        callback = self._on_close
        if callback is not None:
            await callback(self)

    async def move_to(
        self, channel: snowflakes.SnowflakeishOr[channels.GuildVoiceChannel], *, timeout: float | None = None
    ) -> None:
        """Move this connection to another voice channel.

        The move is performed through the main gateway. Discord responds with new
        ``VOICE_STATE_UPDATE`` and ``VOICE_SERVER_UPDATE`` events; the connection
        reconnects with the fresh token and session ID.
        """
        del timeout
        if self._app is None:
            msg = "moving a voice connection requires a gateway application"
            raise errors.VoiceStateError(msg)
        shard = self._app.shards[self._shard_id]
        await shard.update_voice_state(guild=self._guild_id, channel=channel)
        self._channel_id = snowflakes.Snowflake(channel)

    async def join(self) -> None:
        """Wait for the connection to close."""
        if self._closed_future is not None:
            await self._closed_future

    async def notify(self, event: gateway_voice_events.VoiceEvent) -> None:
        """Process a voice state/server update from the main gateway."""
        from xuanqiao.events import voice_events as events

        if isinstance(event, events.VoiceStateUpdateEvent):
            if event.state.user_id != self._user_id:
                return
            if event.state.channel_id is None:
                await self.disconnect()
                return
            if event.state.channel_id != self._channel_id:
                self._channel_id = event.state.channel_id
                self._resume_allowed = False
                if event.state.session_id:
                    self._session_id = event.state.session_id
                # The matching VOICE_SERVER_UPDATE (which follows a move) carries
                # the fresh token and triggers the reconnect.
            elif event.state.session_id and event.state.session_id != self._session_id:
                self._session_id = event.state.session_id
                self._resume_allowed = False
        elif isinstance(event, events.VoiceServerUpdateEvent):
            if event.guild_id != self._guild_id:
                return
            if event.endpoint:
                self._endpoint = event.endpoint
            self._token = event.token
            # A new voice server update means a new session: resume is no longer
            # valid, the connection has to identify from scratch.
            self._resume_allowed = False
            self._schedule_reconnect()

    # ------------------------------------------------------------------
    # Reconnection
    # ------------------------------------------------------------------
    def _schedule_reconnect(self) -> None:
        if self._disconnecting or self._closed:
            return
        if self._reconnect_task is not None and not self._reconnect_task.done():
            return
        self._reconnect_task = asyncio.create_task(self._reconnect(), name="xuanqiao-voice-reconnect")

    async def _reconnect(self) -> None:
        async with self._reconnect_lock:
            if self._disconnecting or self._closed:
                return
            if await self._try_resume():
                return
            for attempt in range(1, _RECONNECT_ATTEMPTS + 1):
                _LOGGER.debug("reconnecting voice connection (attempt %s)", attempt)
                try:
                    await self._close_transport()
                    self._connected.clear()
                    await self._connect()
                except Exception as exc:
                    _LOGGER.warning("voice reconnect attempt %s failed: %s", attempt, exc)
                    await asyncio.sleep(_RECONNECT_DELAY * attempt)
                else:
                    return
            _LOGGER.error("voice reconnect failed after %s attempts", _RECONNECT_ATTEMPTS)
            await self.disconnect()

    async def _try_resume(self) -> bool:
        """Resume the existing session when the transport is still valid.

        Resuming keeps the SSRC, the transport key, the DAVE group and the
        player, so a short WebSocket drop does not interrupt audio. Returns
        ``False`` when a full identify is required instead.
        """
        gateway = self._gateway
        if not self._resume_allowed or gateway is None or self._media is None or not gateway.can_resume:
            return False

        _LOGGER.debug("resuming voice session for guild %s", self._guild_id)
        try:
            await gateway.resume_connection(timeout=self._timeout)
        except Exception as exc:
            _LOGGER.warning("voice resume failed, falling back to identify: %s", exc)
            self._resume_allowed = False
            return False

        self._connected.set()
        _LOGGER.info("resumed voice session for guild %s (ssrc=%s)", self._guild_id, gateway.ssrc)
        return True

    async def _close_transport(self) -> None:
        if self._player is not None:
            with contextlib.suppress(Exception):
                await self._player.stop()
        if self._media is not None:
            await self._media.close()
            self._media = None
        if self._gateway is not None:
            self._gateway.on_closed = None
            await self._gateway.close()
            self._gateway = None

    async def _teardown(self) -> None:
        if self._closed:
            return
        self._closed = True
        self._disconnecting = True
        if self._reconnect_task is not None:
            self._reconnect_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._reconnect_task
            self._reconnect_task = None
        if self._player is not None:
            with contextlib.suppress(Exception):
                await self._player.close()
            self._player = None
        await self._receiver.close()
        await self._close_transport()
        self._connected.clear()

    # ------------------------------------------------------------------
    # Gateway callbacks
    # ------------------------------------------------------------------
    async def _on_gateway_closed(self, reason: object) -> None:
        if self._disconnecting or self._closed:
            return
        _LOGGER.debug("voice gateway closed (reason=%r)", reason)
        if isinstance(reason, errors.VoiceGatewayClosedError) and not reason.can_reconnect:
            if reason.code in {4006, 4009}:
                # The old session cannot be resumed, but the voice server still
                # accepts a fresh identify with the current token.
                self._resume_allowed = False
                self._schedule_reconnect()
                return
            await self.disconnect()
            return
        self._schedule_reconnect()

    async def _on_gateway_speaking(self, user_id: int | None, ssrc: int, speaking: int) -> None:
        if user_id is None:
            return
        if self._media is not None:
            self._media.map_ssrc(ssrc, user_id)
        self._dispatch(
            voice_events.VoiceSpeakingUpdateEvent(
                app=self._app,
                guild_id=self._guild_id,
                channel_id=self._channel_id,
                user_id=snowflakes.Snowflake(user_id),
                ssrc=ssrc,
                speaking=speaking,
            )
            if self._app is not None
            else None
        )

    async def _on_clients_connect(self, user_ids: tuple[int, ...]) -> None:
        self._dispatch(
            voice_events.VoiceClientConnectEvent(
                app=self._app,
                guild_id=self._guild_id,
                channel_id=self._channel_id,
                user_ids=tuple(snowflakes.Snowflake(user_id) for user_id in user_ids),
            )
            if self._app is not None
            else None
        )

    async def _on_clients_disconnect(self, user_id: int) -> None:
        if self._media is not None:
            self._media.unmap_user(user_id)
        self._receiver.drop_user(user_id)
        self._dispatch(
            voice_events.VoiceClientDisconnectEvent(
                app=self._app,
                guild_id=self._guild_id,
                channel_id=self._channel_id,
                user_id=snowflakes.Snowflake(user_id),
            )
            if self._app is not None
            else None
        )

    async def _on_dave_state(self, protocol_version: int, ready: bool, epoch: int | None) -> None:
        gateway = self._gateway
        if self._media is not None:
            self._media.update_dave_state(
                gateway.dave if gateway is not None else None,
                protocol_version=protocol_version,
                downgraded=protocol_version == 0,
            )
        self._dispatch(
            voice_events.VoiceDaveStateEvent(
                app=self._app,
                guild_id=self._guild_id,
                channel_id=self._channel_id,
                protocol_version=protocol_version,
                ready=ready,
                epoch=epoch,
            )
            if self._app is not None
            else None
        )

    def _on_audio(self, user_id: int, opus_frame: bytes) -> None:
        self._receiver.push(user_id, opus_frame)

    def _on_media_error(self, exc: BaseException) -> None:
        _LOGGER.debug("voice media error: %s", exc)

    def _dispatch(self, event: object) -> None:
        if event is None or self._app is None:
            return
        dispatch = getattr(self._app, "dispatch", None)
        if dispatch is None:
            return
        try:
            dispatch(event)
        except Exception:
            _LOGGER.exception("failed to dispatch a voice event")

    async def _set_speaking(self, speaking: bool) -> None:
        gateway = self._gateway
        if gateway is not None:
            await gateway.set_speaking(speaking)

    # ------------------------------------------------------------------
    # Audio API
    # ------------------------------------------------------------------
    async def play(self, source: sources.AudioSource, *, volume: float | None = None, loop: bool = False) -> None:
        """Enqueue an audio source for playback."""
        player = self._player
        if player is None:
            msg = "voice connection is not connected"
            raise errors.VoiceStateError(msg)
        await player.play(source, volume=volume, loop=loop)

    async def wait_for_audio(self) -> None:
        """Wait until the playback queue is empty."""
        player = self._player
        if player is not None:
            await player.wait()

    async def pause(self) -> None:
        """Pause playback."""
        if self._player is not None:
            await self._player.pause()

    async def resume(self) -> None:
        """Resume playback."""
        if self._player is not None:
            await self._player.resume()

    async def stop(self) -> None:
        """Stop playback and clear the queue."""
        if self._player is not None:
            await self._player.stop()

    @property
    def volume(self) -> float:
        return self._player.volume if self._player is not None else 1.0

    @volume.setter
    def volume(self, value: float) -> None:
        if self._player is not None:
            self._player.volume = value

    @property
    def is_playing(self) -> bool:
        return self._player is not None and self._player.is_playing

    @property
    def is_paused(self) -> bool:
        return self._player is not None and self._player.is_paused

    def add_audio_sink(self, sink: audio.AudioSink | audio.AudioCallbackT) -> None:
        """Register a receiver for decoded incoming audio."""
        self._receiver.add_sink(sink)

    def remove_audio_sink(self, sink: audio.AudioSink | audio.AudioCallbackT) -> None:
        """Unregister an incoming audio sink."""
        self._receiver.remove_sink(sink)

    # ------------------------------------------------------------------
    # Inspection
    # ------------------------------------------------------------------
    @property
    def ssrc(self) -> int | None:
        return self._gateway.ssrc if self._gateway is not None else None

    @property
    def mode(self) -> str | None:
        media = self._media
        return media.encryption.mode.value if media is not None and media.encryption is not None else None

    @property
    def dave_protocol_version(self) -> int:
        return self._gateway.dave_protocol_version if self._gateway is not None else 0

    @property
    def privacy_code(self) -> str | None:
        gateway = self._gateway
        if gateway is None or gateway.dave is None:
            return None
        return gateway.dave.voice_privacy_code

    @property
    def latency(self) -> float | None:
        gateway = self._gateway
        return gateway.latency if gateway is not None else None

    @property
    def udp_latency(self) -> float | None:
        media = self._media
        return media.udp.latency if media is not None and media.udp is not None else None

    @property
    def dave_session(self) -> dave.DaveBackend | None:
        gateway = self._gateway
        return gateway.dave if gateway is not None else None

    @property
    def participants(self) -> typing.Mapping[int, int]:
        """Map of user ID to SSRC for participants observed in the channel."""
        media = self._media
        if media is None:
            return {}
        return dict(media.user_to_ssrc)
