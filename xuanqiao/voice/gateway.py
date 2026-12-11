# Copyright (c) 2026-present, TangSan
# SPDX-License-Identifier: MIT

"""Discord voice gateway (WebSocket v8) implementation.

This module owns the voice control plane only: the WebSocket handshake,
heartbeats, select-protocol, speaking state and DAVE signalling. Audio framing
and transport encryption live in :mod:`xuanqiao.voice.connection` and
:mod:`xuanqiao.voice.encryption`.

References
----------
- https://discord.com/developers/docs/topics/voice-connections
- https://discord.com/developers/docs/topics/opcodes-and-status-codes#voice
"""

from __future__ import annotations

__all__: tuple[str, ...] = ("VOICE_GATEWAY_VERSION", "VoiceGateway", "VoiceReady", "VoiceSessionDescription")

import asyncio
import contextlib
import dataclasses
import enum
import inspect
import json
import logging
import struct
import time
import typing

import aiohttp

from xuanqiao import snowflakes
from xuanqiao.voice import errors
from xuanqiao.voice.dave import DaveConfig
from xuanqiao.voice.dave import create_backend

if typing.TYPE_CHECKING:
    from xuanqiao.voice.dave import DaveBackend

_LOGGER: typing.Final[logging.Logger] = logging.getLogger("xuanqiao.voice.gateway")

VOICE_GATEWAY_VERSION: typing.Final[int] = 8

_HELLO_TIMEOUT = 15.0


class VoiceOp(enum.IntEnum):
    """Voice gateway opcodes."""

    IDENTIFY = 0
    SELECT_PROTOCOL = 1
    READY = 2
    HEARTBEAT = 3
    SESSION_DESCRIPTION = 4
    SPEAKING = 5
    HEARTBEAT_ACK = 6
    RESUME = 7
    HELLO = 8
    RESUMED = 9
    CLIENTS_CONNECT = 11
    CLIENT_DISCONNECT = 13
    MEDIA_SINK_WANTS = 15
    DAVE_PREPARE_TRANSITION = 21
    DAVE_EXECUTE_TRANSITION = 22
    DAVE_TRANSITION_READY = 23
    DAVE_PREPARE_EPOCH = 24
    DAVE_MLS_EXTERNAL_SENDER = 25
    DAVE_MLS_KEY_PACKAGE = 26
    DAVE_MLS_PROPOSALS = 27
    DAVE_MLS_COMMIT_WELCOME = 28
    DAVE_MLS_ANNOUNCE_COMMIT_TRANSITION = 29
    DAVE_MLS_WELCOME = 30
    DAVE_MLS_INVALID_COMMIT_WELCOME = 31


@dataclasses.dataclass(frozen=True, slots=True)
class VoiceReady:
    """The ``Ready`` payload of the voice gateway."""

    ssrc: int
    ip: str
    port: int
    modes: tuple[str, ...]
    experiments: tuple[str, ...] = ()


@dataclasses.dataclass(frozen=True, slots=True)
class VoiceSessionDescription:
    """The ``Session Description`` payload of the voice gateway."""

    mode: str
    secret_key: bytes
    dave_protocol_version: int


AsyncCallback = typing.Callable[..., typing.Awaitable[None] | None]


class VoiceGateway:
    """A single voice WebSocket connection."""

    __slots__ = (
        "_channel_id",
        "_close_code",
        "_closed",
        "_closed_event",
        "_dave",
        "_dave_config",
        "_dave_downgraded",
        "_dave_version",
        "_enable_dave",
        "_endpoint",
        "_external_sender",
        "_fatal_error",
        "_gateway_version",
        "_guild_id",
        "_heartbeat_interval",
        "_heartbeat_task",
        "_hello_event",
        "_http",
        "_key_package_task",
        "_latency",
        "_missed_acks",
        "_pending_transitions",
        "_reader_task",
        "_ready",
        "_ready_event",
        "_recognized_users",
        "_resumed_event",
        "_seq",
        "_session",
        "_session_event",
        "_session_id",
        "_ssl",
        "_token",
        "_user_id",
        "_ws",
        "on_clients_connect",
        "on_clients_disconnect",
        "on_closed",
        "on_dave_state",
        "on_ready",
        "on_session_description",
        "on_speaking",
    )

    def __init__(
        self,
        *,
        guild_id: int,
        channel_id: int,
        user_id: int,
        session_id: str,
        token: str,
        endpoint: str,
        dave_config: DaveConfig | None = None,
        enable_dave: bool = True,
        ssl: bool | None = None,
    ) -> None:
        self._guild_id = int(guild_id)
        self._channel_id = int(channel_id)
        self._user_id = int(user_id)
        self._session_id = session_id
        self._token = token
        self._endpoint = endpoint
        self._dave_config = dave_config or DaveConfig()
        self._enable_dave = enable_dave
        self._ssl = ssl

        self._ws: aiohttp.ClientWebSocketResponse | None = None
        self._http: aiohttp.ClientSession | None = None
        self._heartbeat_task: asyncio.Task[None] | None = None
        self._reader_task: asyncio.Task[None] | None = None
        self._key_package_task: asyncio.Task[None] | None = None
        self._hello_event = asyncio.Event()
        self._ready_event = asyncio.Event()
        self._session_event = asyncio.Event()
        self._resumed_event = asyncio.Event()
        self._closed_event = asyncio.Event()
        self._closed = False
        self._close_code: int | None = None
        self._fatal_error: BaseException | None = None
        self._ready: VoiceReady | None = None
        self._session: VoiceSessionDescription | None = None
        self._seq = -1
        self._latency: float | None = None
        self._missed_acks = 0
        self._heartbeat_interval = 0.0
        self._gateway_version = 0

        self._dave: DaveBackend | None = None
        self._dave_version = 0
        self._dave_downgraded = False
        self._external_sender: bytes | None = None
        self._recognized_users: set[int] = {self._user_id}
        self._pending_transitions: dict[int, int] = {}

        self.on_ready: AsyncCallback | None = None
        self.on_session_description: AsyncCallback | None = None
        self.on_speaking: AsyncCallback | None = None
        self.on_clients_connect: AsyncCallback | None = None
        self.on_clients_disconnect: AsyncCallback | None = None
        self.on_dave_state: AsyncCallback | None = None
        self.on_closed: AsyncCallback | None = None

    # ------------------------------------------------------------------
    # Public state
    # ------------------------------------------------------------------
    @property
    def guild_id(self) -> int:
        return self._guild_id

    @property
    def channel_id(self) -> int:
        return self._channel_id

    @property
    def user_id(self) -> int:
        return self._user_id

    @property
    def ssrc(self) -> int | None:
        return self._ready.ssrc if self._ready is not None else None

    @property
    def ready(self) -> VoiceReady | None:
        return self._ready

    @property
    def session(self) -> VoiceSessionDescription | None:
        return self._session

    @property
    def dave(self) -> DaveBackend | None:
        return self._dave

    @property
    def dave_protocol_version(self) -> int:
        return self._dave_version

    @property
    def gateway_version(self) -> int:
        """Voice gateway version reported by the server in ``Hello`` (0 if unknown)."""
        return self._gateway_version

    @property
    def dave_downgraded(self) -> bool:
        return self._dave_downgraded

    @property
    def latency(self) -> float | None:
        return self._latency

    @property
    def seq(self) -> int:
        return self._seq

    @property
    def close_code(self) -> int | None:
        return self._close_code

    @property
    def is_connected(self) -> bool:
        return self._ws is not None and not self._closed and self._session is not None

    @property
    def recognized_users(self) -> frozenset[int]:
        return frozenset(self._recognized_users)

    # ------------------------------------------------------------------
    # Connection lifecycle
    # ------------------------------------------------------------------
    async def connect(self, *, timeout: float = 15.0) -> VoiceReady:
        """Open the WebSocket, identify and wait for the ``Ready`` payload."""
        self._seq = -1
        self._ready = None
        self._session = None
        try:
            await self._open_socket(timeout)
            await self._send_identify()
            await asyncio.wait_for(self._ready_event.wait(), timeout)
            if self._fatal_error is not None:
                raise self._fatal_error  # noqa: TRY301
            assert self._ready is not None
        except Exception:
            await self.close()
            raise
        else:
            return self._ready

    @property
    def can_resume(self) -> bool:
        """Whether the current session can be resumed after a transport drop."""
        return self._ready is not None and bool(self._session_id) and bool(self._token)

    async def resume_connection(self, *, timeout: float = 15.0) -> VoiceReady:
        """Reconnect the WebSocket and resume the interrupted voice session.

        Resuming keeps the SSRC, the transport key and the DAVE MLS group, so
        playback and decryption continue without a new handshake. If the voice
        server rejects the resume the caller is expected to fall back to a full
        identify.
        """
        if not self.can_resume:
            msg = "voice session cannot be resumed"
            raise errors.VoiceStateError(msg)

        # A rejected resume closes the socket, which would otherwise be treated
        # as a fatal gateway failure before the caller can fall back.
        callback = self.on_closed
        self.on_closed = None
        try:
            await self._close_socket()
            await self._open_socket(timeout)
            await self.resume()
            await self.wait_for_resume(timeout=timeout)
            if self._fatal_error is not None:
                raise self._fatal_error  # noqa: TRY301
            assert self._ready is not None
        except Exception:
            await self.close()
            raise
        finally:
            self.on_closed = callback
        return self._ready

    async def wait_for_session_description(self, *, timeout: float = 15.0) -> VoiceSessionDescription:
        """Wait until Discord sends the transport encryption key."""
        await asyncio.wait_for(self._session_event.wait(), timeout)
        if self._fatal_error is not None:
            raise self._fatal_error
        assert self._session is not None
        return self._session

    async def select_protocol(self, address: str, port: int, mode: str) -> None:
        """Send voice opcode 1 exactly once per session."""
        await self.send_json(
            {
                "op": int(VoiceOp.SELECT_PROTOCOL),
                "d": {"protocol": "udp", "data": {"address": address, "port": port, "mode": mode}},
            }
        )

    async def set_speaking(self, speaking: bool) -> None:
        """Send a speaking state update (opcode 5)."""
        ssrc = self.ssrc
        if ssrc is None:
            return
        await self.send_json(
            {"op": int(VoiceOp.SPEAKING), "d": {"speaking": 1 if speaking else 0, "delay": 0, "ssrc": ssrc}}
        )

    async def set_media_sink_wants(self, wants: typing.Mapping[int, int], *, default: int = 100) -> None:
        """Ask the SFU which SSRCs to send (opcode 15)."""
        payload: dict[str, int] = {"any": default}
        for ssrc, value in wants.items():
            payload[str(ssrc)] = value
        await self.send_json({"op": int(VoiceOp.MEDIA_SINK_WANTS), "d": payload})

    async def resume(self) -> None:
        """Send opcode 7 to resume an interrupted session."""
        await self.send_json(
            {
                "op": int(VoiceOp.RESUME),
                "d": {
                    "server_id": str(self._guild_id),
                    "session_id": self._session_id,
                    "token": self._token,
                    "seq_ack": self._seq,
                },
            }
        )

    async def wait_for_resume(self, *, timeout: float = 15.0) -> None:
        """Wait for the ``Resumed`` opcode."""
        await asyncio.wait_for(self._resumed_event.wait(), timeout)

    async def close(self, code: int = 1000, reason: str = "", *, keep_dave: bool = False) -> None:
        """Close the WebSocket and release its resources.

        ``keep_dave`` leaves the MLS session intact so that a later resume can
        reuse it; it is only appropriate while the transport is being replaced.
        """
        if self._dave is not None and not keep_dave:
            with contextlib.suppress(Exception):
                self._dave.close()
            self._dave = None
        await self._close_socket(code, reason)

    async def _open_socket(self, timeout: float) -> None:
        """Open the WebSocket and wait for ``Hello``."""
        self._closed = False
        self._close_code = None
        self._fatal_error = None
        self._hello_event.clear()
        self._ready_event.clear()
        self._session_event.clear()
        self._resumed_event.clear()
        self._closed_event.clear()

        url = self._build_url()
        _LOGGER.debug("connecting to voice gateway %s", url)
        self._http = aiohttp.ClientSession()
        if self._ssl is None:
            socket = self._http.ws_connect(url, max_msg_size=0, heartbeat=None)
        else:
            socket = self._http.ws_connect(url, max_msg_size=0, ssl=self._ssl, heartbeat=None)
        self._ws = await asyncio.wait_for(socket, timeout)
        self._reader_task = asyncio.create_task(self._reader(), name="xuanqiao-voice-gateway-reader")
        await asyncio.wait_for(self._hello_event.wait(), _HELLO_TIMEOUT)

    async def _close_socket(self, code: int = 1000, reason: str = "") -> None:
        """Close the WebSocket and its tasks, keeping the DAVE session."""
        current = asyncio.current_task()
        for task in (self._heartbeat_task, self._reader_task, self._key_package_task):
            if task is not None and task is not current:
                task.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await task
        self._heartbeat_task = None
        self._reader_task = None
        self._key_package_task = None

        ws = self._ws
        self._ws = None
        if ws is not None and not ws.closed:
            with contextlib.suppress(Exception):
                await ws.close(code=code, message=reason.encode())
        if self._http is not None:
            with contextlib.suppress(Exception):
                await self._http.close()
            self._http = None
        self._closed = True
        self._closed_event.set()

    # ------------------------------------------------------------------
    # Sending
    # ------------------------------------------------------------------
    async def send_json(self, payload: typing.Mapping[str, typing.Any]) -> None:
        ws = self._ws
        if ws is None or ws.closed:
            msg = "voice gateway is not connected"
            raise errors.VoiceStateError(msg)
        await ws.send_str(json.dumps(payload, separators=(",", ":")))

    async def send_binary(self, op: int, payload: bytes) -> None:
        ws = self._ws
        if ws is None or ws.closed:
            msg = "voice gateway is not connected"
            raise errors.VoiceStateError(msg)
        await ws.send_bytes(bytes((op,)) + payload)

    async def _send_identify(self) -> None:
        max_version = self._dave_config.protocol_version if self._enable_dave else 0
        await self.send_json(
            {
                "op": int(VoiceOp.IDENTIFY),
                "d": {
                    "server_id": str(self._guild_id),
                    "user_id": str(self._user_id),
                    "session_id": self._session_id,
                    "token": self._token,
                    "max_dave_protocol_version": max_version,
                },
            }
        )

    # ------------------------------------------------------------------
    # Receive loop
    # ------------------------------------------------------------------
    async def _reader(self) -> None:  # noqa: PLR0912
        assert self._ws is not None
        try:
            async for message in self._ws:
                if message.type is aiohttp.WSMsgType.TEXT:
                    payload = json.loads(message.data)
                    seq = payload.get("seq")
                    if isinstance(seq, int):
                        self._seq = seq
                    await self._handle_json(int(payload["op"]), payload.get("d") or {})
                elif message.type is aiohttp.WSMsgType.BINARY:
                    data = typing.cast("bytes", message.data)
                    if len(data) < 3:
                        continue
                    seq, op = struct.unpack_from(">HB", data)
                    self._seq = seq
                    await self._handle_binary(op, data[3:])
                elif message.type is aiohttp.WSMsgType.CLOSED:
                    self._close_code = self._ws.close_code
                    break
                elif message.type is aiohttp.WSMsgType.ERROR:
                    raise errors.VoiceGatewayClosedError(self._ws.close_code, str(self._ws.exception()))  # noqa: TRY301
        except asyncio.CancelledError:
            raise
        except errors.VoiceGatewayClosedError:
            raise
        except Exception as exc:  # surfaced to the connection owner
            self._fatal_error = exc
            _LOGGER.debug("voice gateway reader stopped: %s", exc)
        finally:
            self._closed = True
            self._closed_event.set()
            if self._fatal_error is None and self._close_code is None:
                self._close_code = self._ws.close_code
            if self.on_closed is not None:
                await self._call(self.on_closed, self._fatal_error or self._close_code)

    async def _handle_json(self, op: int, data: typing.Mapping[str, typing.Any]) -> None:  # noqa: C901, PLR0912, PLR0915
        if op == VoiceOp.HELLO:
            version = data.get("v")
            if isinstance(version, int):
                self._gateway_version = version
                if version < VOICE_GATEWAY_VERSION:
                    _LOGGER.warning(
                        "voice gateway negotiated v%s but v%s was requested; "
                        "opcodes or buffered resume may behave differently",
                        version,
                        VOICE_GATEWAY_VERSION,
                    )
                elif version > VOICE_GATEWAY_VERSION:
                    _LOGGER.info(
                        "voice gateway negotiated v%s, newer than the v%s requested", version, VOICE_GATEWAY_VERSION
                    )
            else:
                _LOGGER.debug("voice Hello did not include a gateway version")
            self._heartbeat_interval = float(data["heartbeat_interval"]) / 1000.0
            self._hello_event.set()
            self._start_heartbeat()
        elif op == VoiceOp.READY:
            self._ready = VoiceReady(
                ssrc=int(data["ssrc"]),
                ip=str(data["ip"]),
                port=int(data["port"]),
                modes=tuple(str(mode) for mode in data.get("modes", ())),
                experiments=tuple(str(item) for item in data.get("experiments", ())),
            )
            self._ready_event.set()
            if self.on_ready is not None:
                await self._call(self.on_ready, self._ready)
        elif op == VoiceOp.HEARTBEAT_ACK:
            self._missed_acks = 0
        elif op == VoiceOp.RESUMED:
            self._resumed_event.set()
        elif op == VoiceOp.SESSION_DESCRIPTION:
            secret_key = data.get("secret_key", ())
            self._session = VoiceSessionDescription(
                mode=str(data["mode"]),
                secret_key=bytes(int(value) & 0xFF for value in secret_key),
                dave_protocol_version=int(data.get("dave_protocol_version", 0)),
            )
            await self._init_dave(self._session.dave_protocol_version)
            await self.set_speaking(False)
            self._session_event.set()
            if self.on_session_description is not None:
                await self._call(self.on_session_description, self._session)
        elif op == VoiceOp.SPEAKING:
            user_id = int(data["user_id"]) if "user_id" in data else None
            ssrc = int(data["ssrc"])
            speaking = int(data["speaking"])
            if self.on_speaking is not None:
                await self._call(self.on_speaking, user_id, ssrc, speaking)
        elif op == VoiceOp.CLIENTS_CONNECT:
            user_ids = tuple(int(value) for value in data.get("user_ids", ()))
            self._recognized_users.update(user_ids)
            self._add_dave_users(user_ids)
            if self.on_clients_connect is not None:
                await self._call(self.on_clients_connect, user_ids)
        elif op == VoiceOp.CLIENT_DISCONNECT:
            user_id = int(data["user_id"])
            self._recognized_users.discard(user_id)
            if self._dave is not None:
                self._remove_dave_user(user_id)
            if self.on_clients_disconnect is not None:
                await self._call(self.on_clients_disconnect, user_id)
        elif op == VoiceOp.DAVE_PREPARE_TRANSITION:
            transition_id = int(data["transition_id"])
            protocol_version = int(data["protocol_version"])
            self._pending_transitions[transition_id] = protocol_version
            if self._dave is not None:
                self._dave.prepare_transition(transition_id, protocol_version)
                if transition_id == 0:
                    self._pending_transitions.pop(transition_id, None)
                else:
                    if protocol_version == 0:
                        self._dave.set_passthrough_mode(True)
                    await self.send_json(
                        {"op": int(VoiceOp.DAVE_TRANSITION_READY), "d": {"transition_id": transition_id}}
                    )
            if self.on_dave_state is not None:
                await self._call(self.on_dave_state, protocol_version, bool(self._dave and self._dave.ready), None)
        elif op == VoiceOp.DAVE_EXECUTE_TRANSITION:
            transition_id = int(data["transition_id"])
            version = self._pending_transitions.pop(transition_id, self._dave_version)
            if self._dave is not None:
                self._dave.execute_transition(transition_id)
                if version > 0 and self._dave_downgraded:
                    self._dave_downgraded = False
                    self._dave.set_passthrough_mode(False, 10)
            self._dave_version = version
            if self.on_dave_state is not None:
                await self._call(self.on_dave_state, version, bool(self._dave and self._dave.ready), None)
        elif op == VoiceOp.DAVE_PREPARE_EPOCH:
            epoch = int(data["epoch"])
            protocol_version = int(data["protocol_version"])
            if epoch == 1:
                self._reinit_dave(protocol_version)
        elif op == VoiceOp.DAVE_MLS_INVALID_COMMIT_WELCOME:
            transition_id = int(data.get("transition_id", 0))
            await self._recover_dave(transition_id)
        else:
            _LOGGER.debug("unhandled voice gateway opcode %s", op)

    async def _handle_binary(self, op: int, payload: bytes) -> None:  # noqa: PLR0912, PLR0915
        if op == VoiceOp.DAVE_MLS_EXTERNAL_SENDER:
            self._external_sender = payload
            if self._dave is not None:
                try:
                    self._dave.set_external_sender(payload)
                except Exception as exc:
                    await self._fail_dave(exc)
        elif op == VoiceOp.DAVE_MLS_PROPOSALS:
            if self._dave is None or len(payload) < 1:
                return
            operation = payload[0]
            proposals = payload[1:]
            try:
                from xuanqiao.voice.dave import ProposalsOperation

                result = self._dave.process_proposals(
                    ProposalsOperation.APPEND if operation == 0 else ProposalsOperation.REVOKE,
                    proposals,
                    tuple(self._recognized_users),
                )
            except Exception as exc:
                _LOGGER.warning("failed to process DAVE proposals: %s", exc)
                return
            if result is not None:
                commit = result.commit or b""
                welcome = result.welcome or b""
                if commit:
                    await self.send_binary(VoiceOp.DAVE_MLS_COMMIT_WELCOME, commit + welcome)
        elif op == VoiceOp.DAVE_MLS_ANNOUNCE_COMMIT_TRANSITION:
            if self._dave is None or len(payload) < 2:
                return
            transition_id = struct.unpack_from(">H", payload)[0]
            commit = payload[2:]
            try:
                applied = self._dave.process_commit(commit)
                if applied:
                    self._pending_transitions[transition_id] = self._dave_version
                    self._dave.prepare_transition(transition_id, self._dave_version)
                    if transition_id != 0:
                        await self.send_json(
                            {"op": int(VoiceOp.DAVE_TRANSITION_READY), "d": {"transition_id": transition_id}}
                        )
                if self.on_dave_state is not None:
                    await self._call(self.on_dave_state, self._dave_version, self._dave.ready, self._dave.epoch)
            except Exception as exc:
                await self._recover_dave(transition_id, exc)
        elif op == VoiceOp.DAVE_MLS_WELCOME:
            if self._dave is None or len(payload) < 2:
                return
            transition_id = struct.unpack_from(">H", payload)[0]
            welcome = payload[2:]
            try:
                self._dave.process_welcome(welcome, tuple(self._recognized_users))
                self._pending_transitions[transition_id] = self._dave_version
                self._dave.prepare_transition(transition_id, self._dave_version)
                if transition_id != 0:
                    await self.send_json(
                        {"op": int(VoiceOp.DAVE_TRANSITION_READY), "d": {"transition_id": transition_id}}
                    )
                if self.on_dave_state is not None:
                    await self._call(self.on_dave_state, self._dave_version, self._dave.ready, self._dave.epoch)
            except Exception as exc:
                await self._recover_dave(transition_id, exc)
        else:
            _LOGGER.debug("unhandled binary voice opcode %s (%d bytes)", op, len(payload))

    # ------------------------------------------------------------------
    # DAVE
    # ------------------------------------------------------------------
    async def _init_dave(self, version: int) -> None:
        if version <= 0:
            self._dave_version = 0
            self._dave_downgraded = True
            if self._enable_dave:
                _LOGGER.warning("voice server negotiated DAVE v0; media is protected by transport encryption only")
            if self._dave is not None:
                with contextlib.suppress(Exception):
                    self._dave.set_passthrough_mode(True)
                    self._dave.reset()
            return

        if not self._enable_dave:
            msg = "Discord requires DAVE but this voice connection disabled it"
            self._fatal_error = errors.DaveUnavailableError(msg)
            with contextlib.suppress(Exception):
                await self.close(4017, "DAVE required")
            return

        self._dave_version = version
        self._dave_downgraded = False
        try:
            self._create_dave(version)
            assert self._dave is not None
            if self._external_sender is not None:
                self._dave.set_external_sender(self._external_sender)
            self._add_dave_users(self._recognized_users)
            key_package = self._dave.get_serialized_key_package()
            await self.send_binary(VoiceOp.DAVE_MLS_KEY_PACKAGE, key_package)
        except Exception as exc:
            await self._fail_dave(exc)
            return

        if self.on_dave_state is not None:
            await self._call(self.on_dave_state, version, self._dave.ready, self._dave.epoch)

    def _create_dave(self, version: int) -> None:
        if self._dave is not None:
            with contextlib.suppress(Exception):
                self._dave.close()
        config = dataclasses.replace(self._dave_config, protocol_version=version)
        self._dave = create_backend(config, user_id=self._user_id, channel_id=self._channel_id)
        # libdave derives the outbound codec from the SSRC, so it must know our
        # SSRC before the first frame is encrypted.
        if self._ready is not None:
            self._dave.set_ssrc(self._ready.ssrc)

    def _reinit_dave(self, version: int) -> None:
        if version <= 0:
            self._dave_version = 0
            self._dave_downgraded = True
            if self._dave is not None:
                with contextlib.suppress(Exception):
                    self._dave.reset()
                    self._dave.set_passthrough_mode(True)
            return

        self._dave_version = version
        try:
            self._create_dave(version)
            assert self._dave is not None
            if self._external_sender is not None:
                self._dave.set_external_sender(self._external_sender)
            self._add_dave_users(self._recognized_users)
            key_package = self._dave.get_serialized_key_package()
        except Exception as exc:
            _LOGGER.warning("failed to reinitialise DAVE: %s", exc)
            self._dave = None
            return

        self._key_package_task = asyncio.create_task(self.send_binary(VoiceOp.DAVE_MLS_KEY_PACKAGE, key_package))
        self._key_package_task.add_done_callback(_log_task_exception)

    def _add_dave_users(self, user_ids: typing.Iterable[int]) -> None:
        dave = self._dave
        if dave is None:
            return
        add = getattr(dave, "add_recognized_user", None)
        if add is None:
            return
        for user_id in user_ids:
            with contextlib.suppress(Exception):
                add(user_id)

    def _remove_dave_user(self, user_id: int) -> None:
        dave = self._dave
        if dave is None:
            return
        remove = getattr(dave, "remove_recognized_user", None)
        if remove is not None:
            with contextlib.suppress(Exception):
                remove(user_id)

    async def _fail_dave(self, exc: BaseException) -> None:
        msg = f"DAVE is required but could not be initialised: {exc}"
        self._fatal_error = errors.DaveUnavailableError(msg)
        _LOGGER.error(msg)
        with contextlib.suppress(Exception):
            await self.close(4017, "DAVE required")

    async def _recover_dave(self, transition_id: int, exc: BaseException | None = None) -> None:
        if exc is not None:
            _LOGGER.warning("DAVE transition %s failed: %s", transition_id, exc)
        with contextlib.suppress(Exception):
            await self.send_json(
                {"op": int(VoiceOp.DAVE_MLS_INVALID_COMMIT_WELCOME), "d": {"transition_id": transition_id}}
            )
        self._reinit_dave(max(self._dave_version, 1))

    # ------------------------------------------------------------------
    # Heartbeat
    # ------------------------------------------------------------------
    def _start_heartbeat(self) -> None:
        if self._heartbeat_task is None or self._heartbeat_task.done():
            self._heartbeat_task = asyncio.create_task(self._heartbeat(), name="xuanqiao-voice-heartbeat")

    async def _heartbeat(self) -> None:
        try:
            while not self._closed:
                await asyncio.sleep(self._heartbeat_interval)
                if self._closed:
                    return
                self._missed_acks += 1
                if self._missed_acks > 2:
                    raise errors.VoiceGatewayClosedError(4000, "voice heartbeat was not acknowledged")  # noqa: TRY301
                await self.send_json(
                    {"op": int(VoiceOp.HEARTBEAT), "d": {"t": int(time.time() * 1000), "seq_ack": self._seq}}
                )
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            _LOGGER.warning("voice heartbeat stopped: %s", exc)
            self._fatal_error = exc
            with contextlib.suppress(Exception):
                # Keep DAVE alive: the connection layer resumes this session.
                await self.close(4000, keep_dave=True)

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def _build_url(self) -> str:
        endpoint = self._endpoint
        for prefix in ("wss://", "https://"):
            if endpoint.startswith(prefix):
                endpoint = endpoint[len(prefix) :]
                break
        endpoint = endpoint.rstrip("/")
        return f"wss://{endpoint}/?v={VOICE_GATEWAY_VERSION}"

    async def _call(self, callback: AsyncCallback, *args: typing.Any) -> None:  # noqa: ANN401
        try:
            result = callback(*args)
            if inspect.isawaitable(result):
                await result
        except Exception:
            _LOGGER.exception("voice gateway callback raised")


def _log_task_exception(task: asyncio.Task[None]) -> None:
    if task.cancelled():
        return
    exc = task.exception()
    if exc is not None:
        _LOGGER.warning("voice background task failed: %s", exc)


_ = snowflakes  # re-exported typing helper kept for future use
