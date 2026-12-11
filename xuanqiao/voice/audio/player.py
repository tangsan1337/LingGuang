# Copyright (c) 2026-present, XuanQiao contributors
# SPDX-License-Identifier: MIT

"""Paced Opus audio player."""

from __future__ import annotations

__all__: tuple[str, ...] = ("SILENCE_FRAME", "AudioPlayer")

import array
import asyncio
import contextlib
import dataclasses
import logging
import sys
import typing

from xuanqiao.voice import errors
from xuanqiao.voice.audio.opus import FRAME_DURATION
from xuanqiao.voice.audio.opus import PCM_FRAME_SIZE
from xuanqiao.voice.audio.opus import OpusEncoder

if typing.TYPE_CHECKING:
    from xuanqiao.voice.audio import sources

_LOGGER: typing.Final[logging.Logger] = logging.getLogger("xuanqiao.voice.audio.player")

#: Opus DTX / silence frame recommended by Discord's voice documentation.
SILENCE_FRAME: typing.Final[bytes] = b"\xf8\xff\xfe"

_SEND_SILENCE_FRAMES = 5

SendOpusT = typing.Callable[[bytes], typing.Awaitable[None]]
SpeakingCallbackT = typing.Callable[[bool], typing.Awaitable[None]]


@dataclasses.dataclass(slots=True)
class _Request:
    source: sources.AudioSource
    volume: float
    loop: bool


class AudioPlayer:
    """Play :class:`~xuanqiao.voice.audio.sources.AudioSource` objects.

    The player is transport-agnostic: the voice connection supplies an async
    callback that is responsible for DAVE encryption, transport encryption and
    sending the resulting RTP packet. The player only produces Opus frames and
    paces them at 20 ms intervals.
    """

    __slots__ = (
        "_closed",
        "_current",
        "_encoder",
        "_on_speaking",
        "_paused",
        "_queue",
        "_send_opus",
        "_speaking",
        "_task",
        "_volume",
    )

    def __init__(
        self, send_opus: SendOpusT, *, on_speaking: SpeakingCallbackT | None = None, volume: float = 1.0
    ) -> None:
        self._send_opus = send_opus
        self._on_speaking = on_speaking
        self._volume = _clamp_volume(volume)
        self._queue: asyncio.Queue[_Request] = asyncio.Queue()
        self._current: _Request | None = None
        self._task: asyncio.Task[None] | None = None
        self._paused = asyncio.Event()
        self._paused.set()
        self._closed = False
        self._encoder: OpusEncoder | None = None
        self._speaking = False

    @property
    def volume(self) -> float:
        """Playback volume multiplier (0.0 to 2.0)."""
        return self._volume

    @volume.setter
    def volume(self, value: float) -> None:
        self._volume = _clamp_volume(value)

    @property
    def is_playing(self) -> bool:
        """Whether a source is currently being played."""
        return self._current is not None

    @property
    def is_paused(self) -> bool:
        """Whether playback is paused."""
        return not self._paused.is_set()

    @property
    def queued(self) -> int:
        """Number of sources waiting to be played."""
        return self._queue.qsize()

    @property
    def current(self) -> sources.AudioSource | None:
        """The source currently being played, if any."""
        return self._current.source if self._current is not None else None

    async def play(self, source: sources.AudioSource, *, volume: float | None = None, loop: bool = False) -> None:
        """Enqueue a source for playback.

        Playback starts automatically and this coroutine returns as soon as the
        source has been queued. Await :meth:`wait` to block until the queue is
        empty.
        """
        if self._closed:
            msg = "cannot play audio on a closed player"
            raise errors.VoiceStateError(msg)
        await self._queue.put(_Request(source, self._volume if volume is None else _clamp_volume(volume), loop))
        if self._task is None or self._task.done():
            self._task = asyncio.create_task(self._worker(), name="xuanqiao-voice-player")

    async def wait(self) -> None:
        """Wait until the queue has been fully played and the player idles."""
        task = self._task
        if task is not None:
            await asyncio.gather(task, return_exceptions=False)

    async def pause(self) -> None:
        """Pause playback after the current frame."""
        self._paused.clear()

    async def resume(self) -> None:
        """Resume paused playback."""
        self._paused.set()

    async def stop(self) -> None:
        """Stop playback, clear the queue and leave the speaking state."""
        while not self._queue.empty():
            request = self._queue.get_nowait()
            with contextlib.suppress(Exception):
                await request.source.close()
        self._current = None
        task = self._task
        self._task = None
        if task is not None:
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task
        await self._set_speaking(False)

    async def close(self) -> None:
        """Release all resources held by the player."""
        self._closed = True
        await self.stop()
        if self._encoder is not None:
            self._encoder.close()
            self._encoder = None

    async def _worker(self) -> None:
        try:
            while not self._closed:
                request = await self._queue.get()
                self._current = request
                try:
                    await self._play_request(request)
                finally:
                    self._current = None
                    with contextlib.suppress(Exception):
                        await request.source.close()
                    self._queue.task_done()
                if self._queue.empty():
                    await self._set_speaking(False)
                    return
        except asyncio.CancelledError:
            raise
        except Exception:
            _LOGGER.exception("voice audio player stopped after an unexpected error")
        finally:
            await self._set_speaking(False)

    async def _play_request(self, request: _Request) -> None:  # noqa: PLR0912
        if self._encoder is None:
            self._encoder = OpusEncoder()
        encoder = self._encoder
        loop = asyncio.get_running_loop()
        next_deadline = loop.time()
        spoke = False

        while not self._closed:
            async for frame in request.source:
                if self._closed:
                    return
                if not self._paused.is_set():
                    await self._paused.wait()
                if len(frame) != PCM_FRAME_SIZE:
                    msg = f"audio source yielded a {len(frame)}-byte frame, expected {PCM_FRAME_SIZE}"
                    raise errors.AudioCodecError(msg)

                if not spoke:
                    await self._set_speaking(True)
                    spoke = True

                pcm = _scale_pcm(frame, request.volume)
                try:
                    opus = encoder.encode(pcm)
                except errors.AudioCodecError:
                    _LOGGER.exception("failed to encode an audio frame")
                    continue
                await self._send_opus(opus)

                next_deadline += FRAME_DURATION
                delay = next_deadline - loop.time()
                if delay > 0:
                    await asyncio.sleep(delay)
                else:
                    # We are behind; resynchronise instead of accumulating lag.
                    next_deadline = loop.time()

            if not request.loop:
                break

        if spoke:
            for _ in range(_SEND_SILENCE_FRAMES):
                await self._send_opus(SILENCE_FRAME)
            await self._set_speaking(False)

    async def _set_speaking(self, speaking: bool) -> None:
        if speaking == self._speaking:
            return
        self._speaking = speaking
        if self._on_speaking is not None:
            await self._on_speaking(speaking)


def _clamp_volume(value: float) -> float:
    return max(0.0, min(2.0, value))


def _scale_pcm(pcm: bytes, volume: float) -> bytes:
    if volume == 1.0:
        return pcm
    samples = array.array("h")
    samples.frombytes(pcm)
    if sys.byteorder == "big":
        samples.byteswap()
    for index, sample in enumerate(samples):
        samples[index] = max(-32768, min(32767, int(sample * volume)))
    if sys.byteorder == "big":
        samples.byteswap()
    return samples.tobytes()
