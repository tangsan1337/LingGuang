# Copyright (c) 2026-present, TangSan
# SPDX-License-Identifier: MIT

"""Audio sources for the XuanQiao voice player.

A source is any async iterator yielding raw PCM frames in Discord's wire
format: signed 16-bit little-endian, 48 kHz, stereo, 20 ms per frame
(3840 bytes). Sources are deliberately simple so that custom decoders can be
plugged in without touching the player or the transport.
"""

from __future__ import annotations

__all__: tuple[str, ...] = ("AudioSource", "FFmpegSource", "PCMFileSource", "SilenceSource", "WavFileSource")

import abc
import asyncio
import contextlib
import pathlib
import shutil
import typing
import wave

from xuanqiao.voice import errors
from xuanqiao.voice.audio.opus import CHANNELS
from xuanqiao.voice.audio.opus import FRAME_SIZE
from xuanqiao.voice.audio.opus import PCM_FRAME_SIZE
from xuanqiao.voice.audio.opus import SAMPLE_RATE


class AudioSource(abc.ABC):
    """Base class for PCM audio sources."""

    __slots__: typing.Sequence[str] = ()

    @abc.abstractmethod
    def __aiter__(self) -> typing.AsyncIterator[bytes]:
        """Iterate over 20 ms PCM frames."""

    async def close(self) -> None:
        """Release any resources held by the source."""
        return


class PCMFileSource(AudioSource):
    """Read raw PCM s16le 48 kHz stereo data from a file."""

    __slots__ = ("_closed", "_handle", "_path")

    def __init__(self, path: str | pathlib.Path) -> None:
        self._path = pathlib.Path(path)
        self._handle: typing.IO[bytes] | None = None
        self._closed = False

    def __aiter__(self) -> typing.AsyncIterator[bytes]:
        return self._iterate()

    async def _iterate(self) -> typing.AsyncIterator[bytes]:
        if self._handle is None:
            self._handle = self._path.open("rb")
        try:
            while not self._closed:
                frame = await asyncio.to_thread(self._handle.read, PCM_FRAME_SIZE)
                if not frame:
                    return
                if len(frame) < PCM_FRAME_SIZE:
                    frame = frame.ljust(PCM_FRAME_SIZE, b"\x00")
                yield frame
        finally:
            await self.close()

    async def close(self) -> None:
        self._closed = True
        if self._handle is not None:
            await asyncio.to_thread(self._handle.close)
            self._handle = None


class WavFileSource(AudioSource):
    """Read a WAV file, converting mono to stereo where necessary.

    The file must be 48 kHz and 16-bit. Resampling is intentionally not
    attempted silently; use :class:`FFmpegSource` for arbitrary formats.
    """

    __slots__ = ("_closed", "_handle", "_path")

    def __init__(self, path: str | pathlib.Path) -> None:
        self._path = pathlib.Path(path)
        self._handle: wave.Wave_read | None = None
        self._closed = False

    def __aiter__(self) -> typing.AsyncIterator[bytes]:
        return self._iterate()

    def _open(self) -> wave.Wave_read:
        handle = wave.open(str(self._path), "rb")  # noqa: SIM115
        if handle.getframerate() != SAMPLE_RATE:
            handle.close()
            msg = f"WAV sample rate must be {SAMPLE_RATE} Hz, got {handle.getframerate()}"
            raise errors.AudioCodecError(msg)
        if handle.getsampwidth() != 2:
            handle.close()
            msg = "only 16-bit PCM WAV files are supported"
            raise errors.AudioCodecError(msg)
        if handle.getnchannels() not in {1, CHANNELS}:
            handle.close()
            msg = "only mono or stereo WAV files are supported"
            raise errors.AudioCodecError(msg)
        return handle

    async def _iterate(self) -> typing.AsyncIterator[bytes]:
        if self._handle is None:
            self._handle = self._open()
        handle = self._handle
        mono = handle.getnchannels() == 1
        # ``readframes`` counts sample frames per channel, so read one 20 ms
        # frame worth (960) regardless of the channel count. A mono frame is
        # duplicated into stereo below, producing PCM_FRAME_SIZE bytes.
        frames_per_chunk = FRAME_SIZE
        try:
            while not self._closed:
                data = await asyncio.to_thread(handle.readframes, frames_per_chunk)
                if not data:
                    return
                if mono:
                    # Duplicate each 16-bit sample into both channels.
                    samples = memoryview(data).cast("h")
                    stereo = bytearray(len(samples) * 4)
                    out = memoryview(stereo).cast("h")
                    out[0::2] = samples
                    out[1::2] = samples
                    data = bytes(stereo)
                if len(data) < PCM_FRAME_SIZE:
                    data = data.ljust(PCM_FRAME_SIZE, b"\x00")
                yield data
        finally:
            await self.close()

    async def close(self) -> None:
        self._closed = True
        if self._handle is not None:
            await asyncio.to_thread(self._handle.close)
            self._handle = None


class FFmpegSource(AudioSource):
    """Decode any media file through ``ffmpeg`` into Discord PCM frames."""

    __slots__ = ("_closed", "_path", "_process")

    def __init__(self, path: str | pathlib.Path, *, executable: str = "ffmpeg") -> None:
        if shutil.which(executable) is None:
            msg = f"{executable!r} was not found on PATH"
            raise errors.AudioCodecError(msg)
        self._path = pathlib.Path(path)
        self._process: asyncio.subprocess.Process | None = None
        self._closed = False

    def __aiter__(self) -> typing.AsyncIterator[bytes]:
        return self._iterate()

    async def _iterate(self) -> typing.AsyncIterator[bytes]:
        process = await asyncio.create_subprocess_exec(
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-i",
            str(self._path),
            "-f",
            "s16le",
            "-ac",
            str(CHANNELS),
            "-ar",
            str(SAMPLE_RATE),
            "-",
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL,
        )
        self._process = process
        assert process.stdout is not None
        try:
            while not self._closed:
                data = await process.stdout.readexactly(PCM_FRAME_SIZE)
                yield data
        except asyncio.IncompleteReadError as exc:
            if exc.partial:
                yield exc.partial.ljust(PCM_FRAME_SIZE, b"\x00")
        finally:
            await self.close()

    async def close(self) -> None:
        self._closed = True
        process = self._process
        self._process = None
        if process is not None and process.returncode is None:
            process.terminate()
            with contextlib.suppress(ProcessLookupError):
                await process.wait()


class SilenceSource(AudioSource):
    """Generate silence for a fixed number of 20 ms frames."""

    __slots__ = ("_frames",)

    def __init__(self, *, seconds: float = 1.0) -> None:
        self._frames = max(0, round(seconds / 0.02))

    def __aiter__(self) -> typing.AsyncIterator[bytes]:
        return self._iterate()

    async def _iterate(self) -> typing.AsyncIterator[bytes]:
        frame = b"\x00" * PCM_FRAME_SIZE
        for _ in range(self._frames):
            yield frame
