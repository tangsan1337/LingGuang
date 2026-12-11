# Copyright (c) 2026-present, XuanQiao contributors
# SPDX-License-Identifier: MIT

"""Voice audio engine: Opus, sources, player and receiver."""

from __future__ import annotations

__all__: tuple[str, ...] = (
    "PCM_FRAME_SIZE",
    "SILENCE_FRAME",
    "AudioCallbackT",
    "AudioPlayer",
    "AudioReceiver",
    "AudioSink",
    "AudioSource",
    "FFmpegSource",
    "OpusDecoder",
    "OpusEncoder",
    "PCMFileSource",
    "SilenceSource",
    "WavFileSource",
    "opus_available",
)

from xuanqiao.voice.audio.opus import PCM_FRAME_SIZE
from xuanqiao.voice.audio.opus import OpusDecoder
from xuanqiao.voice.audio.opus import OpusEncoder
from xuanqiao.voice.audio.opus import opus_available
from xuanqiao.voice.audio.player import SILENCE_FRAME
from xuanqiao.voice.audio.player import AudioPlayer
from xuanqiao.voice.audio.receiver import AudioCallbackT
from xuanqiao.voice.audio.receiver import AudioReceiver
from xuanqiao.voice.audio.receiver import AudioSink
from xuanqiao.voice.audio.sources import AudioSource
from xuanqiao.voice.audio.sources import FFmpegSource
from xuanqiao.voice.audio.sources import PCMFileSource
from xuanqiao.voice.audio.sources import SilenceSource
from xuanqiao.voice.audio.sources import WavFileSource
