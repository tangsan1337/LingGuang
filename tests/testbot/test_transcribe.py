from __future__ import annotations

import array
import asyncio
import math
import sys
import types

import pytest

transcribe = pytest.importorskip("testbot.transcribe")

_RATE = 48_000
_FRAME_SAMPLES = 960


def _frame(amplitude: int, *, frequency: float = 440.0) -> bytes:
    samples = array.array("h")
    for index in range(_FRAME_SAMPLES):
        value = int(amplitude * math.sin(2 * math.pi * frequency * index / _RATE))
        samples.append(value)
        samples.append(value)
    return samples.tobytes()


def _collect(frames: list[bytes], *, user_id: int = 1) -> list[tuple[int, bytes]]:
    queue: asyncio.Queue[transcribe.Utterance] = asyncio.Queue()
    collector = transcribe.SegmentCollector(queue)
    for frame in frames:
        collector.write(user_id, frame)
    collector.flush()

    result: list[tuple[int, bytes]] = []
    while not queue.empty():
        result.append(queue.get_nowait())
    return result


def test_resample_frame_is_16k_mono() -> None:
    mono = transcribe.resample_frame(_frame(10_000))
    assert len(mono) == 320


def test_resample_frame_preserves_level() -> None:
    pcm = array.array("h", [30_000] * (_FRAME_SAMPLES * 2)).tobytes()
    mono = transcribe.resample_frame(pcm)
    assert set(mono) == {30_000}


def test_resample_frame_rejects_partial_samples() -> None:
    assert len(transcribe.resample_frame(b"\x01\x00\x02")) == 0


def test_silence_is_ignored() -> None:
    assert _collect([_frame(0)] * 100) == []


def test_speech_becomes_one_utterance() -> None:
    utterances = _collect([_frame(12_000)] * 50)

    assert len(utterances) == 1
    user_id, pcm = utterances[0]
    assert user_id == 1
    # 50 frames of 320 samples, 16-bit mono.
    assert len(pcm) == 50 * 320 * 2


def test_hangover_splits_utterances() -> None:
    frames = [_frame(12_000)] * 30 + [_frame(0)] * 40 + [_frame(12_000)] * 30

    utterances = _collect(frames)

    assert len(utterances) == 2
    assert len(utterances[0][1]) == 70 * 320 * 2
    assert len(utterances[1][1]) == 30 * 320 * 2


def test_short_noise_is_dropped() -> None:
    assert _collect([_frame(12_000)] * 10 + [_frame(0)] * 40) == []


def test_preroll_keeps_the_onset() -> None:
    utterances = _collect([_frame(0)] * 5 + [_frame(12_000)] * 30)

    assert len(utterances) == 1
    assert len(utterances[0][1]) == 35 * 320 * 2


def test_users_are_buffered_separately() -> None:
    queue: asyncio.Queue[transcribe.Utterance] = asyncio.Queue()
    collector = transcribe.SegmentCollector(queue)

    for frame in [_frame(12_000)] * 30:
        collector.write(1, frame)
    for frame in [_frame(12_000)] * 40:
        collector.write(2, frame)
    collector.flush()

    result = []
    while not queue.empty():
        result.append(queue.get_nowait())

    assert [user_id for user_id, _ in result] == [1, 2]


class _FakeAudio:
    def __init__(self, data: bytes) -> None:
        self.data = data

    def astype(self, dtype: object) -> _FakeAudio:
        return self

    def __truediv__(self, other: object) -> _FakeAudio:
        return self


def test_transcriber_converts_pcm_and_joins_segments(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, object] = {}
    pcm = b"\x00\x00" * 160

    class FakeSegment:
        def __init__(self, text: str) -> None:
            self.text = text

    class FakeModel:
        def __init__(self, name: str, *, device: str, compute_type: str) -> None:
            captured["model"] = (name, device, compute_type)

        def transcribe(self, audio: object, **kwargs: object) -> tuple[object, object]:
            captured["audio"] = audio
            captured["kwargs"] = kwargs
            return iter([FakeSegment(" hello "), FakeSegment("world ")]), object()

    fake_numpy = types.SimpleNamespace(float32="float32", frombuffer=lambda data, dtype: _FakeAudio(data))
    monkeypatch.setitem(sys.modules, "faster_whisper", types.SimpleNamespace(WhisperModel=FakeModel))
    monkeypatch.setitem(sys.modules, "numpy", fake_numpy)

    transcriber = transcribe.Transcriber(model_name="tiny", device="cpu", compute_type="int8", language="ru")

    assert transcriber.transcribe(pcm) == "hello world"
    assert captured["model"] == ("tiny", "cpu", "int8")
    assert captured["kwargs"]["language"] == "ru"

    audio = captured["audio"]
    assert isinstance(audio, _FakeAudio)
    assert audio.data == pcm
