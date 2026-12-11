# Copyright (c) 2026-present, TangSan
# SPDX-License-Identifier: MIT

"""Local speech-to-text for the XuanQiao test bot.

The voice receiver hands us decoded 48 kHz stereo PCM per participant. This
module downmixes and decimates it to 16 kHz mono, splits it into utterances
with a simple energy gate and feeds each utterance to faster-whisper.

Nothing leaves the machine: the model runs locally. Transcription still
requires the consent of the people whose voice is being recorded.
"""

from __future__ import annotations

__all__ = (
    "SegmentCollector",
    "Transcriber",
    "Utterance",
    "faster_whisper_available",
    "get_transcriber",
    "resample_frame",
)

import array
import collections
import importlib
import importlib.util
import math
import threading
import typing

from xuanqiao.voice.audio import AudioSink

if typing.TYPE_CHECKING:
    import asyncio

_INPUT_RATE = 48_000
_OUTPUT_RATE = 16_000
_DECIMATION = _INPUT_RATE // _OUTPUT_RATE

#: RMS below this value (in int16 units, about -42 dBFS) counts as silence.
_SILENCE_RMS = 0.008 * 32768
#: How long silence must last before an utterance is considered finished.
_HANGOVER_FRAMES = 40  # 0.8 s
#: Audio kept from before the first loud frame, so the onset is not clipped.
_PREROLL_FRAMES = 10  # 0.2 s
#: Shorter utterances are treated as noise and dropped.
_MIN_SPEECH_FRAMES = 25  # 0.5 s
#: Longer utterances are cut so that transcription latency stays bounded.
_MAX_UTTERANCE_FRAMES = 750  # 15 s

#: One decoded utterance: the speaker and 16 kHz mono int16 PCM.
Utterance = tuple[int, bytes]


class _TranscriptionSegment(typing.Protocol):
    text: str


class _WhisperModel(typing.Protocol):
    """The subset of the faster-whisper model used here."""

    def transcribe(
        self,
        audio: typing.Any,  # noqa: ANN401
        *,
        language: str | None = None,
        vad_filter: bool = False,
        beam_size: int = 5,
        condition_on_previous_text: bool = False,
    ) -> tuple[typing.Iterable[_TranscriptionSegment], object]: ...


def faster_whisper_available() -> bool:
    """Whether the optional ``faster-whisper`` package is installed."""
    return importlib.util.find_spec("faster_whisper") is not None


def resample_frame(pcm: bytes) -> array.array[int]:
    """Downmix a 48 kHz stereo frame to 16 kHz mono.

    The channel pair is averaged and every three samples are box-filtered into
    one. This is a cheap anti-aliasing filter, which is sufficient for speech
    recognition.
    """
    usable = len(pcm) - (len(pcm) % 4)
    samples = array.array("h")
    samples.frombytes(pcm[:usable])
    if len(samples) < 2:
        return array.array("h")

    mono = array.array("h", ((samples[index] + samples[index + 1]) // 2 for index in range(0, len(samples) - 1, 2)))
    return array.array(
        "h",
        (
            sum(mono[index : index + _DECIMATION]) // _DECIMATION
            for index in range(0, len(mono) - _DECIMATION + 1, _DECIMATION)
        ),
    )


def _rms(samples: array.array[int]) -> float:
    if not samples:
        return 0.0
    return math.sqrt(sum(value * value for value in samples) / len(samples))


class _Utterance:
    """Audio buffered for one speaker until the utterance ends."""

    __slots__ = ("frames", "preroll", "silence_frames", "speaking", "speech_frames")

    def __init__(self, *, preroll_frames: int) -> None:
        self.frames: list[bytes] = []
        self.preroll: collections.deque[bytes] = collections.deque(maxlen=preroll_frames)
        self.speaking = False
        self.silence_frames = 0
        self.speech_frames = 0

    def reset(self) -> None:
        self.frames.clear()
        self.preroll.clear()
        self.speaking = False
        self.silence_frames = 0
        self.speech_frames = 0


class SegmentCollector(AudioSink):
    """An audio sink that splits speech into utterances.

    Finished utterances are pushed into ``queue`` as ``(user_id, pcm)`` where
    ``pcm`` is 16 kHz mono signed 16-bit little-endian audio.
    """

    __slots__ = (
        "_closed",
        "_hangover_frames",
        "_max_frames",
        "_min_speech_frames",
        "_preroll_frames",
        "_queue",
        "_silence_rms",
        "_states",
    )

    def __init__(
        self,
        queue: asyncio.Queue[Utterance],
        *,
        silence_rms: float = _SILENCE_RMS,
        hangover_frames: int = _HANGOVER_FRAMES,
        preroll_frames: int = _PREROLL_FRAMES,
        min_speech_frames: int = _MIN_SPEECH_FRAMES,
        max_frames: int = _MAX_UTTERANCE_FRAMES,
    ) -> None:
        self._queue = queue
        self._silence_rms = silence_rms
        self._hangover_frames = hangover_frames
        self._preroll_frames = preroll_frames
        self._min_speech_frames = min_speech_frames
        self._max_frames = max_frames
        self._states: dict[int, _Utterance] = {}
        self._closed = False

    def write(self, user_id: int, pcm: bytes) -> None:
        """Consume one decoded 20 ms stereo frame from ``user_id``."""
        if self._closed:
            return

        frame = resample_frame(pcm)
        if not frame:
            return
        encoded = frame.tobytes()

        state = self._states.get(user_id)
        if state is None:
            state = _Utterance(preroll_frames=self._preroll_frames)
            self._states[user_id] = state

        if _rms(frame) >= self._silence_rms:
            if not state.speaking:
                state.speaking = True
                state.frames.extend(state.preroll)
                state.preroll.clear()
            state.frames.append(encoded)
            state.speech_frames += 1
            state.silence_frames = 0
        elif state.speaking:
            state.frames.append(encoded)
            state.silence_frames += 1
            if state.silence_frames >= self._hangover_frames:
                self._emit(user_id, state)
                return
        else:
            state.preroll.append(encoded)

        if state.speaking and len(state.frames) >= self._max_frames:
            self._emit(user_id, state)

    def flush(self) -> None:
        """Emit every active utterance, e.g. when the capture window ends."""
        for user_id, state in tuple(self._states.items()):
            if state.speaking:
                self._emit(user_id, state)
        self._states.clear()

    def close(self) -> None:
        """Stop accepting frames and flush what is left."""
        if self._closed:
            return
        self._closed = True
        self.flush()

    def _emit(self, user_id: int, state: _Utterance) -> None:
        if state.speech_frames >= self._min_speech_frames and state.frames:
            self._queue.put_nowait((user_id, b"".join(state.frames)))
        state.reset()


class Transcriber:
    """A lazily loaded faster-whisper model."""

    __slots__ = ("_compute_type", "_device", "_language", "_lock", "_model", "_model_name")

    def __init__(
        self, *, model_name: str = "small", device: str = "cpu", compute_type: str = "int8", language: str | None = None
    ) -> None:
        self._model_name = model_name
        self._device = device
        self._compute_type = compute_type
        self._language = language
        self._model: _WhisperModel | None = None
        self._lock = threading.Lock()

    def _load(self) -> _WhisperModel:
        module = importlib.import_module("faster_whisper")
        with self._lock:
            if self._model is None:
                self._model = typing.cast(
                    "_WhisperModel",
                    module.WhisperModel(self._model_name, device=self._device, compute_type=self._compute_type),
                )
        return self._model

    def warm_up(self) -> None:
        """Load (and download on first use) the model."""
        self._load()

    def transcribe(self, pcm: bytes) -> str:
        """Transcribe 16 kHz mono int16 PCM and return plain text."""
        model = self._load()
        # Pass float32 audio directly: faster-whisper otherwise decodes the
        # buffer through PyAV, which is unnecessary for raw PCM.
        numpy = importlib.import_module("numpy")
        audio = numpy.frombuffer(pcm, dtype="<i2").astype(numpy.float32) / 32768.0

        segments, _info = model.transcribe(
            audio, language=self._language, vad_filter=True, beam_size=5, condition_on_previous_text=False
        )
        return " ".join(segment.text.strip() for segment in segments).strip()


_TRANSCRIBERS: dict[tuple[str, str, str, str | None], Transcriber] = {}
_TRANSCRIBER_LOCK = threading.Lock()


def get_transcriber(
    *, model_name: str = "small", device: str = "cpu", compute_type: str = "int8", language: str | None = None
) -> Transcriber:
    """Return the process-wide transcriber for this configuration."""
    key = (model_name, device, compute_type, language)
    with _TRANSCRIBER_LOCK:
        transcriber = _TRANSCRIBERS.get(key)
        if transcriber is None:
            transcriber = Transcriber(
                model_name=model_name, device=device, compute_type=compute_type, language=language
            )
            _TRANSCRIBERS[key] = transcriber
        return transcriber
