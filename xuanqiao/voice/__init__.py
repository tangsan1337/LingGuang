# Copyright (c) 2026-present, TangSan
# SPDX-License-Identifier: MIT

"""Voice transport primitives, audio engine and DAVE integration.

The voice subsystem is deliberately layered:

``xuanqiao.voice.udp`` / ``rtp`` / ``encryption``
    Transport: UDP, RTP framing and AEAD transport encryption.
``xuanqiao.voice.gateway``
    Voice gateway (WebSocket v8) handshake, heartbeats and DAVE signalling.
``xuanqiao.voice.dave``
    End-to-end encryption backends (official libdave or davey).
``xuanqiao.voice.audio``
    Opus codec, audio player, receiver and sources/sinks.
``xuanqiao.voice.connection``
    Glue that implements the framework's public voice connection API.
"""

from __future__ import annotations

from xuanqiao.voice.connection import VoiceConnectionImpl
from xuanqiao.voice.dave.backend import DAVE_PROTOCOL_VERSION
from xuanqiao.voice.dave.backend import DaveConfig
from xuanqiao.voice.encryption import EncryptionMode
from xuanqiao.voice.encryption import TransportEncryption
from xuanqiao.voice.encryption import negotiate_mode
from xuanqiao.voice.gateway import VOICE_GATEWAY_VERSION
from xuanqiao.voice.gateway import VoiceGateway
from xuanqiao.voice.rtp import RTPPacket
from xuanqiao.voice.udp import VoiceUDP

# ``VOICE_GATEWAY_VERSION`` is re-exported from ``xuanqiao.voice.gateway`` so the
# voice gateway version has a single source of truth.

__all__: tuple[str, ...] = (
    "DAVE_PROTOCOL_VERSION",
    "VOICE_GATEWAY_VERSION",
    "DaveConfig",
    "EncryptionMode",
    "RTPPacket",
    "TransportEncryption",
    "VoiceConnectionImpl",
    "VoiceGateway",
    "VoiceUDP",
    "connect",
    "negotiate_mode",
)


async def connect(
    app: object,
    guild: object,
    channel: object,
    *,
    deaf: bool = False,
    mute: bool = False,
    timeout: float = 15.0,
    dave_config: DaveConfig | None = None,
    enable_dave: bool = True,
) -> VoiceConnectionImpl:
    """Connect to a voice channel through an application's voice component.

    Parameters
    ----------
    app:
        A gateway bot (anything exposing a ``voice`` component).
    guild:
        The guild or guild ID.
    channel:
        The voice channel or channel ID.
    """
    voice_component = getattr(app, "voice", None)
    if voice_component is None:
        msg = "the application does not expose a voice component"
        raise TypeError(msg)
    return await voice_component.connect(
        guild, channel, deaf=deaf, mute=mute, timeout=timeout, dave_config=dave_config, enable_dave=enable_dave
    )
