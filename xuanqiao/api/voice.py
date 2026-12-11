# Copyright (c) 2020 Nekokatt
# Copyright (c) 2021-present davfsa
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.
"""Interfaces used to describe voice client implementations."""

from __future__ import annotations

__all__: typing.Sequence[str] = ("VoiceComponent", "VoiceConnection")

import abc
import typing

if typing.TYPE_CHECKING:
    from typing import Self

    from xuanqiao import channels
    from xuanqiao import guilds
    from xuanqiao import snowflakes
    from xuanqiao.events import voice_events
    from xuanqiao.voice.audio import AudioCallbackT
    from xuanqiao.voice.audio import AudioSink
    from xuanqiao.voice.audio import AudioSource
    from xuanqiao.voice.dave import DaveBackend
    from xuanqiao.voice.dave import DaveConfig

    _VoiceConnectionT = typing.TypeVar("_VoiceConnectionT", bound="VoiceConnection")


class VoiceComponent(abc.ABC):
    """Interface for a voice system implementation."""

    __slots__: typing.Sequence[str] = ()

    @property
    @abc.abstractmethod
    def is_alive(self) -> bool:
        """Whether this component is alive."""

    @property
    @abc.abstractmethod
    def connections(self) -> typing.Mapping[snowflakes.Snowflake, VoiceConnection]:
        """Return a mapping of guild-id to active voice connection."""

    @abc.abstractmethod
    async def close(self) -> None:
        """Shut down all connections, waiting for them to terminate.

        Once this is done, unsubscribe from any events.

        If you simply wish to disconnect every connection, use
        [`xuanqiao.api.VoiceComponent.disconnect`][] instead.
        """

    @abc.abstractmethod
    async def disconnect(self, guild: snowflakes.SnowflakeishOr[guilds.PartialGuild]) -> None:
        """Disconnect from a given guild.

        Parameters
        ----------
        guild
            The guild to disconnect from.
        """

    @abc.abstractmethod
    async def disconnect_all(self) -> None:
        """Disconnect all the active voice connections."""

    @abc.abstractmethod
    async def connect_to(
        self,
        guild: snowflakes.SnowflakeishOr[guilds.Guild],
        channel: snowflakes.SnowflakeishOr[channels.GuildVoiceChannel],
        voice_connection_type: type[_VoiceConnectionT],
        *,
        deaf: bool = False,
        mute: bool = False,
        timeout: int | None = 5,  # noqa: ASYNC109
        **kwargs: object,
    ) -> _VoiceConnectionT:
        """Connect to a given voice channel.

        Parameters
        ----------
        guild
            The guild to connect to.
        channel
            The channel or channel ID to connect to.
        voice_connection_type
            The type of voice connection to use. This should be initialized
            internally using the [`xuanqiao.api.voice.VoiceConnection.initialize`][]
            classmethod.
        deaf
            If [`True`][], the client will enter the voice channel deafened
            (thus unable to hear other users).
        mute
            If [`True`][], the client will enter the voice channel muted
            (thus unable to send audio).
        timeout
            The amount of time, in seconds, to wait before erroring when
            connecting to the voice channel. If timeout is [`None`][] there will be
            no timeout.

            !!! warning
                If timeout is [`None`][], this function will be awaited forever if an
                invalid `guild_id` or `channel_id` is provided.
        **kwargs
            Any arguments to provide to the
            [`xuanqiao.api.voice.VoiceConnection.initialize`][] method.

        Returns
        -------
        VoiceConnection
            A voice connection implementation of some sort.
        """

    @abc.abstractmethod
    async def connect(
        self,
        guild: snowflakes.SnowflakeishOr[guilds.PartialGuild],
        channel: snowflakes.SnowflakeishOr[channels.GuildVoiceChannel],
        *,
        deaf: bool = False,
        mute: bool = False,
        timeout: int | None = 5,  # noqa: ASYNC109
        dave_config: DaveConfig | None = None,
        enable_dave: bool = True,
    ) -> VoiceConnection:
        """Connect to a given voice channel using the implementation's default connection type.

        This is a convenience wrapper around
        [`connect_to`][xuanqiao.api.voice.VoiceComponent.connect_to].

        Parameters
        ----------
        guild
            The guild to connect to.
        channel
            The channel or channel ID to connect to.
        deaf
            If [`True`][], the client will enter the voice channel deafened.
        mute
            If [`True`][], the client will enter the voice channel muted.
        timeout
            The amount of time, in seconds, to wait before erroring when
            connecting to the voice channel. If [`None`][], there is no timeout.
        dave_config
            Optional DAVE configuration forwarded to the connection.
        enable_dave
            Whether to negotiate DAVE end-to-end encryption. Implementations
            must fail closed rather than silently downgrading to plaintext.

        Returns
        -------
        VoiceConnection
            The active voice connection.
        """


class VoiceConnection(abc.ABC):
    """An abstract interface for defining how bots can interact with voice.

    Since voice will generally be run in a subprocess to prevent interfering
    with the bot when performing CPU-bound encoding/encryption, any
    implementation of this is expected to implement the appropriate mechanisms
    for communicating with a voice subprocess and controlling it, however, this
    is left to the discretion of each implementation.

    Control is left to the implementation to define how to perform it. The
    idea is to allow various decoders to be implemented to allow this to direct
    interface with other types of system outside this library, such as LavaLink,
    for example.
    """

    __slots__: typing.Sequence[str] = ()

    @classmethod
    @abc.abstractmethod
    async def initialize(
        cls,
        channel_id: snowflakes.Snowflake,
        endpoint: str,
        guild_id: snowflakes.Snowflake,
        on_close: typing.Callable[[Self], typing.Awaitable[None]],
        owner: VoiceComponent,
        session_id: str,
        shard_id: int,
        token: str,
        user_id: snowflakes.Snowflake,
        **kwargs: object,
    ) -> Self:
        """Initialize and connect the voice connection.

        Parameters
        ----------
        channel_id
            The channel ID that the voice connection is actively connected to.
        endpoint
            The voice websocket endpoint to connect to. Will contain the
            protocol at the start (i.e. `wss://`), and end with the **correct**
            port (the port and protocol are sanitized since Discord still
            provide the wrong information four years later).
        guild_id
            The guild ID that the websocket should connect to.
        on_close
            A shutdown hook to invoke when closing a connection to ensure the
            connection is unregistered from the voice component safely.
        owner
            The component that made this connection object.
        session_id
            The voice session ID to use.
        shard_id
            The associated shard ID that the voice connection was generated
            from.
        token
            The voice token to use.
        user_id
            The user ID of the account that just joined the voice channel.
        **kwargs
            Any implementation-specific arguments to provide to the
            voice connection that is being initialized.

        Returns
        -------
        VoiceConnection
            The type of this connection object.
        """

    @property
    @abc.abstractmethod
    def channel_id(self) -> snowflakes.Snowflake:
        """ID of the voice channel this voice connection is in."""

    @property
    @abc.abstractmethod
    def guild_id(self) -> snowflakes.Snowflake:
        """ID of the guild this voice connection is in."""

    @property
    @abc.abstractmethod
    def is_alive(self) -> bool:
        """Whether the connection is alive."""

    @property
    @abc.abstractmethod
    def shard_id(self) -> int:
        """ID of the shard that requested the connection."""

    @property
    @abc.abstractmethod
    def owner(self) -> VoiceComponent:
        """Return the component that is managing this connection."""

    @abc.abstractmethod
    async def disconnect(self) -> None:
        """Signal the process to shut down."""

    @abc.abstractmethod
    async def join(self) -> None:
        """Wait for the process to halt before continuing."""

    @abc.abstractmethod
    async def notify(self, event: voice_events.VoiceEvent) -> None:
        """Submit an event to the voice connection to be processed."""

    @abc.abstractmethod
    async def move_to(
        self,
        channel: snowflakes.SnowflakeishOr[channels.GuildVoiceChannel],
        *,
        timeout: float | None = None,  # noqa: ASYNC109
    ) -> None:
        """Move this connection to another voice channel.

        Parameters
        ----------
        channel
            The channel or channel ID to move to.
        timeout
            Optional timeout for the move handshake.
        """

    @abc.abstractmethod
    async def play(self, source: AudioSource, *, volume: float | None = None, loop: bool = False) -> None:
        """Enqueue an audio source for playback.

        Parameters
        ----------
        source
            The PCM source to play.
        volume
            Per-source volume multiplier in the range ``0.0`` to ``2.0``. If
            [`None`][], the connection volume is used.
        loop
            Whether to restart the source when it ends.
        """

    @abc.abstractmethod
    async def wait_for_audio(self) -> None:
        """Wait until the playback queue is empty."""

    @abc.abstractmethod
    async def pause(self) -> None:
        """Pause playback."""

    @abc.abstractmethod
    async def resume(self) -> None:
        """Resume playback."""

    @abc.abstractmethod
    async def stop(self) -> None:
        """Stop playback and clear the queue."""

    @property
    @abc.abstractmethod
    def volume(self) -> float:
        """The connection playback volume."""

    @volume.setter
    @abc.abstractmethod
    def volume(self, value: float) -> None: ...

    @property
    @abc.abstractmethod
    def is_playing(self) -> bool:
        """Whether audio is currently being played."""

    @property
    @abc.abstractmethod
    def is_paused(self) -> bool:
        """Whether playback is paused."""

    @abc.abstractmethod
    def add_audio_sink(self, sink: AudioSink | AudioCallbackT) -> None:
        """Register a receiver for decoded incoming audio."""

    @abc.abstractmethod
    def remove_audio_sink(self, sink: AudioSink | AudioCallbackT) -> None:
        """Unregister an incoming audio sink."""

    @property
    @abc.abstractmethod
    def ssrc(self) -> int | None:
        """The local RTP synchronization source, if negotiated."""

    @property
    @abc.abstractmethod
    def mode(self) -> str | None:
        """The negotiated transport encryption mode, if any."""

    @property
    @abc.abstractmethod
    def dave_protocol_version(self) -> int:
        """The negotiated DAVE protocol version, or ``0`` when unavailable."""

    @property
    @abc.abstractmethod
    def privacy_code(self) -> str | None:
        """The DAVE voice privacy code, if the backend exposes it."""

    @property
    @abc.abstractmethod
    def latency(self) -> float | None:
        """The voice gateway heartbeat latency in seconds."""

    @property
    @abc.abstractmethod
    def udp_latency(self) -> float | None:
        """The UDP round-trip latency in seconds."""

    @property
    @abc.abstractmethod
    def dave_session(self) -> DaveBackend | None:
        """The active DAVE backend session, if any."""

    @property
    @abc.abstractmethod
    def participants(self) -> typing.Mapping[int, int]:
        """Map of user ID to SSRC for participants observed in the channel."""
