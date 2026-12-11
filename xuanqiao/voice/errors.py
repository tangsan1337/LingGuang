# Copyright (c) 2026-present, XuanQiao contributors
# SPDX-License-Identifier: MIT

"""Errors raised by the :mod:`xuanqiao.voice` subsystem."""

from __future__ import annotations

__all__: tuple[str, ...] = (
    "AudioCodecError",
    "DaveError",
    "DaveUnavailableError",
    "EncryptionError",
    "IPDiscoveryError",
    "RTPError",
    "VoiceConnectionError",
    "VoiceGatewayClosedError",
    "VoiceStateError",
)

from xuanqiao import errors as _errors


class VoiceConnectionError(_errors.VoiceError):
    """Base error raised for voice connection failures."""


class VoiceGatewayClosedError(VoiceConnectionError):
    """Raised when the voice gateway closes unexpectedly.

    Attributes
    ----------
    code:
        The WebSocket close code, if one was provided.
    reason:
        The human readable close reason, if one was provided.
    can_reconnect:
        Whether reconnecting may succeed for this close code.
    """

    __slots__ = ("can_reconnect", "code", "reason")

    #: Close codes after which reconnecting is pointless.
    FATAL_CLOSE_CODES: frozenset[int] = frozenset(
        {
            4004,  # authentication failed
            4006,  # session no longer valid
            4011,  # server not found
            4012,  # unknown protocol
            4014,  # disconnected by Discord
            4016,  # unknown encryption mode
            4017,  # DAVE required but unsupported
            4021,  # rate limited
            4022,  # call terminated
        }
    )

    def __init__(self, code: int | None, reason: str | None = None) -> None:
        self.code = code
        self.reason = reason
        self.can_reconnect = code is None or code not in self.FATAL_CLOSE_CODES
        super().__init__(f"Voice gateway closed (code={code!r}, reason={reason!r})")


class VoiceStateError(VoiceConnectionError):
    """Raised when an operation is not valid for the current connection state."""


class RTPError(VoiceConnectionError):
    """Raised when an RTP packet is malformed or unsupported."""


class EncryptionError(VoiceConnectionError):
    """Raised when transport encryption or decryption fails."""


class AudioCodecError(VoiceConnectionError):
    """Raised when an Opus/PCM codec operation fails or a codec is unavailable."""


class IPDiscoveryError(VoiceConnectionError):
    """Raised when UDP IP discovery does not complete successfully."""


class DaveError(VoiceConnectionError):
    """Raised when the DAVE end-to-end encryption protocol encounters an error."""


class DaveUnavailableError(DaveError):
    """Raised when DAVE is required but no implementation is installed.

    XuanQiao never silently downgrades an E2EE-required call to transport-only
    encryption; callers must install a DAVE backend instead.
    """
