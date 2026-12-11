# Copyright (c) 2026-present, XuanQiao contributors
# SPDX-License-Identifier: MIT

"""Opus receive pipeline for Discord voice."""

from __future__ import annotations

__all__: tuple[str, ...] = ("AudioReceiver", "AudioSink")

import abc
import asyncio
import inspect
import logging
import typing

from xuanqiao.voice import errors
from xuanqiao.voice.audio.opus import OpusDecoder

_LOGGER: typing.Final[logging.Logger] = logging.getLogger("xuanqiao.voice.audio.receiver")


class AudioSink(abc.ABC):
    """A consumer of decoded PCM audio."""

    __slots__: typing.Sequence[str] = ()

    @abc.abstractmethod
    def write(self, user_id: int, pcm: bytes) -> None:
        """Consume one 20 ms PCM frame from ``user_id``."""


AudioCallbackT = typing.Callable[[int, bytes], typing.Awaitable[None] | None]


class AudioReceiver:
    """Decode Opus frames from remote participants and fan them out to sinks."""

    __slots__ = ("_decoders", "_sinks", "_tasks")

    def __init__(self) -> None:
        self._decoders: dict[int, OpusDecoder] = {}
        self._sinks: list[AudioCallbackT] = []
        self._tasks: set[asyncio.Task[None]] = set()

    def add_sink(self, sink: AudioSink | AudioCallbackT) -> None:
        """Register a sink or an async/sync callback ``(user_id, pcm)``."""
        callback = sink.write if isinstance(sink, AudioSink) else sink
        self._sinks.append(callback)

    def remove_sink(self, sink: AudioSink | AudioCallbackT) -> None:
        """Unregister a previously registered sink."""
        callback = sink.write if isinstance(sink, AudioSink) else sink
        try:
            self._sinks.remove(callback)
        except ValueError:
            pass

    def push(self, user_id: int, opus_frame: bytes) -> None:
        """Decode and dispatch one Opus frame received from ``user_id``."""
        decoder = self._decoders.get(user_id)
        if decoder is None:
            try:
                decoder = OpusDecoder()
            except errors.AudioCodecError:
                _LOGGER.exception("cannot receive voice audio: libopus is unavailable")
                return
            self._decoders[user_id] = decoder

        try:
            pcm = decoder.decode(opus_frame)
        except errors.AudioCodecError:
            _LOGGER.debug("dropping an invalid Opus frame from user %s", user_id)
            return

        for callback in tuple(self._sinks):
            try:
                result = callback(user_id, pcm)
            except Exception:
                _LOGGER.exception("audio sink raised while handling audio from user %s", user_id)
                continue
            if inspect.isawaitable(result):
                task = asyncio.ensure_future(result)
                self._tasks.add(task)
                task.add_done_callback(self._tasks.discard)

    def drop_user(self, user_id: int) -> None:
        """Release the decoder for a user who left the call."""
        decoder = self._decoders.pop(user_id, None)
        if decoder is not None:
            decoder.close()

    async def close(self) -> None:
        """Close all decoders and wait for pending async sink callbacks."""
        for decoder in self._decoders.values():
            decoder.close()
        self._decoders.clear()
        if self._tasks:
            await asyncio.gather(*self._tasks, return_exceptions=True)
            self._tasks.clear()
