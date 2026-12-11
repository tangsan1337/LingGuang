# Copyright (c) 2026-present, XuanQiao contributors
# SPDX-License-Identifier: MIT

"""Opus codec access through ctypes.

Discord voice requires Opus at 48 kHz, two channels and 20 ms frames. XuanQiao
does not bundle libopus; install it through your operating system package
manager (``libopus0`` on Debian/Ubuntu, ``opus`` on macOS/Homebrew) or point
``XUANQIAO_OPUS_PATH`` at the shared library.
"""

from __future__ import annotations

__all__: tuple[str, ...] = (
    "CHANNELS",
    "FRAME_DURATION",
    "FRAME_SIZE",
    "SAMPLE_RATE",
    "OpusDecoder",
    "OpusEncoder",
    "opus_available",
)

import ctypes
import ctypes.util
import os
import sys
import typing

from xuanqiao.voice import errors

SAMPLE_RATE: int = 48_000
CHANNELS: int = 2
#: Samples per channel in a 20 ms frame.
FRAME_SIZE: int = 960
FRAME_DURATION: float = 0.02
#: PCM bytes in a 20 ms stereo frame.
PCM_FRAME_SIZE: int = FRAME_SIZE * CHANNELS * 2

_OPUS_OK = 0
_OPUS_APPLICATION_AUDIO = 2049
_OPUS_SET_BITRATE = 4002
_OPUS_SET_COMPLEXITY = 4010
_OPUS_SET_INBAND_FEC = 4012
_OPUS_SET_PACKET_LOSS_PERC = 4014
_OPUS_SET_SIGNAL = 4024
_OPUS_SIGNAL_VOICE = 3001

_MAX_PACKET_SIZE = 4000


def _library_names() -> tuple[str, ...]:
    if sys.platform == "win32":
        return ("opus.dll", "libopus.dll", "libopus-0.dll")
    if sys.platform == "darwin":
        return ("libopus.0.dylib", "libopus.dylib")
    return ("libopus.so.0", "libopus.so")


def _load_library() -> ctypes.CDLL | None:
    candidates: list[str] = []
    env = os.environ.get("XUANQIAO_OPUS_PATH")
    if env:
        candidates.append(env)
    found = ctypes.util.find_library("opus")
    if found:
        candidates.append(found)
    candidates.extend(_library_names())

    for candidate in dict.fromkeys(candidates):
        try:
            library = ctypes.CDLL(candidate)
        except OSError:
            continue
        _configure(library)
        return library
    return None


def _configure(lib: ctypes.CDLL) -> None:
    lib.opus_encoder_create.argtypes = [ctypes.c_int32, ctypes.c_int, ctypes.c_int, ctypes.POINTER(ctypes.c_int)]
    lib.opus_encoder_create.restype = ctypes.c_void_p
    lib.opus_encoder_destroy.argtypes = [ctypes.c_void_p]
    lib.opus_encoder_destroy.restype = None
    lib.opus_encode.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_int32]
    lib.opus_encode.restype = ctypes.c_int32
    lib.opus_encoder_ctl.argtypes = [ctypes.c_void_p, ctypes.c_int]
    lib.opus_encoder_ctl.restype = ctypes.c_int32

    lib.opus_decoder_create.argtypes = [ctypes.c_int32, ctypes.c_int, ctypes.POINTER(ctypes.c_int)]
    lib.opus_decoder_create.restype = ctypes.c_void_p
    lib.opus_decoder_destroy.argtypes = [ctypes.c_void_p]
    lib.opus_decoder_destroy.restype = None
    lib.opus_decode.argtypes = [
        ctypes.c_void_p,
        ctypes.c_void_p,
        ctypes.c_int32,
        ctypes.c_void_p,
        ctypes.c_int,
        ctypes.c_int,
    ]
    lib.opus_decode.restype = ctypes.c_int32
    lib.opus_strerror.argtypes = [ctypes.c_int]
    lib.opus_strerror.restype = ctypes.c_char_p


_library_instance: ctypes.CDLL | None = None
_load_attempted = False


def _library() -> ctypes.CDLL:
    global _library_instance, _load_attempted  # noqa: PLW0603
    if not _load_attempted:
        _library_instance = _load_library()
        _load_attempted = True
    if _library_instance is None:
        msg = "libopus could not be loaded. Install libopus or set XUANQIAO_OPUS_PATH to the shared library path."
        raise errors.AudioCodecError(msg)
    return _library_instance


def opus_available() -> bool:
    """Whether libopus can be loaded."""
    try:
        _library()
    except errors.AudioCodecError:
        return False
    return True


def _opus_error(lib: ctypes.CDLL, code: int) -> str:
    message = lib.opus_strerror(code)
    return message.decode("utf-8", "replace") if message else f"Opus error {code}"


class OpusEncoder:
    """A stateful Opus encoder for Discord voice frames."""

    __slots__ = ("_handle", "_lib")

    def __init__(
        self, *, bitrate: int = 64_000, complexity: int = 10, packet_loss_percent: int = 10, fec: bool = True
    ) -> None:
        self._lib = _library()
        error = ctypes.c_int()
        handle = self._lib.opus_encoder_create(SAMPLE_RATE, CHANNELS, _OPUS_APPLICATION_AUDIO, ctypes.byref(error))
        if not handle or error.value != _OPUS_OK:
            msg = f"failed to create an Opus encoder: {_opus_error(self._lib, error.value)}"
            raise errors.AudioCodecError(msg)
        self._handle: ctypes.c_void_p = handle

        self._ctl(_OPUS_SET_BITRATE, bitrate)
        self._ctl(_OPUS_SET_COMPLEXITY, complexity)
        self._ctl(_OPUS_SET_SIGNAL, _OPUS_SIGNAL_VOICE)
        self._ctl(_OPUS_SET_INBAND_FEC, int(fec))
        self._ctl(_OPUS_SET_PACKET_LOSS_PERC, packet_loss_percent)

    def _ctl(self, request: int, value: int) -> None:
        result = self._lib.opus_encoder_ctl(self._handle, request, ctypes.c_int(value))
        if result < 0:
            msg = f"Opus encoder control {request} failed: {_opus_error(self._lib, result)}"
            raise errors.AudioCodecError(msg)

    def encode(self, pcm: bytes) -> bytes:
        """Encode one 20 ms PCM frame (48 kHz, stereo, signed 16-bit LE)."""
        if len(pcm) != PCM_FRAME_SIZE:
            msg = f"expected {PCM_FRAME_SIZE} bytes of PCM, got {len(pcm)}"
            raise errors.AudioCodecError(msg)
        source = (ctypes.c_uint8 * len(pcm)).from_buffer_copy(pcm)
        output = (ctypes.c_uint8 * _MAX_PACKET_SIZE)()
        written = self._lib.opus_encode(self._handle, source, FRAME_SIZE, output, _MAX_PACKET_SIZE)
        if written < 0:
            msg = f"Opus encoding failed: {_opus_error(self._lib, written)}"
            raise errors.AudioCodecError(msg)
        return bytes(output[:written])

    def close(self) -> None:
        """Destroy the underlying encoder."""
        handle = getattr(self, "_handle", None)
        if handle:
            self._lib.opus_encoder_destroy(handle)
            self._handle = ctypes.c_void_p()

    def __del__(self) -> None:
        try:
            self.close()
        except Exception:  # noqa: S110
            pass


class OpusDecoder:
    """A stateful Opus decoder for Discord voice frames."""

    __slots__ = ("_handle", "_lib")

    def __init__(self) -> None:
        self._lib = _library()
        error = ctypes.c_int()
        handle = self._lib.opus_decoder_create(SAMPLE_RATE, CHANNELS, ctypes.byref(error))
        if not handle or error.value != _OPUS_OK:
            msg = f"failed to create an Opus decoder: {_opus_error(self._lib, error.value)}"
            raise errors.AudioCodecError(msg)
        self._handle: ctypes.c_void_p = handle

    def decode(self, packet: bytes, *, fec: bool = False) -> bytes:
        """Decode an Opus packet into one 20 ms PCM frame."""
        source = (ctypes.c_uint8 * len(packet)).from_buffer_copy(packet) if packet else None
        output = (ctypes.c_uint8 * PCM_FRAME_SIZE)()
        written = self._lib.opus_decode(self._handle, source, len(packet), output, FRAME_SIZE, int(fec))
        if written < 0:
            msg = f"Opus decoding failed: {_opus_error(self._lib, written)}"
            raise errors.AudioCodecError(msg)
        return bytes(output[: written * CHANNELS * 2])

    def decode_loss(self) -> bytes:
        """Conceal a lost packet and return synthetic PCM."""
        output = (ctypes.c_uint8 * PCM_FRAME_SIZE)()
        written = self._lib.opus_decode(self._handle, None, 0, output, FRAME_SIZE, 1)
        if written < 0:
            msg = f"Opus packet loss concealment failed: {_opus_error(self._lib, written)}"
            raise errors.AudioCodecError(msg)
        return bytes(output[: written * CHANNELS * 2])

    def close(self) -> None:
        """Destroy the underlying decoder."""
        handle = getattr(self, "_handle", None)
        if handle:
            self._lib.opus_decoder_destroy(handle)
            self._handle = ctypes.c_void_p()

    def __del__(self) -> None:
        try:
            self.close()
        except Exception:  # noqa: S110
            pass


_ = typing  # typing used in annotations at runtime via __future__ only
