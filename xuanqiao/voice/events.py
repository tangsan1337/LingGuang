# Copyright (c) 2026-present, XuanQiao contributors
# SPDX-License-Identifier: MIT

"""Events emitted by the XuanQiao voice subsystem.

These events are dispatched through the application's normal event manager, so
handlers can subscribe with ``@bot.listen()`` exactly like gateway events.
"""

from __future__ import annotations

__all__: tuple[str, ...] = (
    "VoiceAudioReceiveErrorEvent",
    "VoiceClientConnectEvent",
    "VoiceClientDisconnectEvent",
    "VoiceConnectionEvent",
    "VoiceDaveStateEvent",
    "VoiceReadyEvent",
    "VoiceSpeakingUpdateEvent",
)

import typing

import attrs

from xuanqiao.events import base_events

if typing.TYPE_CHECKING:
    from xuanqiao import snowflakes
    from xuanqiao import traits


@attrs.define(kw_only=True, slots=True, weakref_slot=False)
class VoiceConnectionEvent(base_events.Event):
    """Base class for voice-subsystem events."""

    _app: traits.RESTAware = attrs.field(alias="app", repr=False)
    guild_id: snowflakes.Snowflake = attrs.field()
    channel_id: snowflakes.Snowflake = attrs.field()

    @property
    def app(self) -> traits.RESTAware:
        return self._app


@attrs.define(kw_only=True, slots=True, weakref_slot=False)
class VoiceReadyEvent(VoiceConnectionEvent):
    """Fired once the voice WebSocket and UDP handshakes are complete."""

    ssrc: int = attrs.field()
    mode: str = attrs.field()
    dave_protocol_version: int = attrs.field(default=0)


@attrs.define(kw_only=True, slots=True, weakref_slot=False)
class VoiceSpeakingUpdateEvent(VoiceConnectionEvent):
    """Fired when a participant starts or stops speaking."""

    user_id: snowflakes.Snowflake = attrs.field()
    ssrc: int = attrs.field()
    speaking: int = attrs.field()


@attrs.define(kw_only=True, slots=True, weakref_slot=False)
class VoiceClientConnectEvent(VoiceConnectionEvent):
    """Fired when one or more clients connect to the voice channel."""

    user_ids: tuple[snowflakes.Snowflake, ...] = attrs.field()


@attrs.define(kw_only=True, slots=True, weakref_slot=False)
class VoiceClientDisconnectEvent(VoiceConnectionEvent):
    """Fired when a client disconnects from the voice channel."""

    user_id: snowflakes.Snowflake = attrs.field()


@attrs.define(kw_only=True, slots=True, weakref_slot=False)
class VoiceDaveStateEvent(VoiceConnectionEvent):
    """Fired when the DAVE protocol state changes."""

    protocol_version: int = attrs.field()
    ready: bool = attrs.field()
    epoch: int | None = attrs.field(default=None)


@attrs.define(kw_only=True, slots=True, weakref_slot=False)
class VoiceAudioReceiveErrorEvent(VoiceConnectionEvent):
    """Fired when an incoming audio frame could not be decrypted or decoded."""

    user_id: snowflakes.Snowflake | None = attrs.field(default=None)
    error: str = attrs.field(default="")
