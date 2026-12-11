from __future__ import annotations

import io
import wave

import pytest

from xuanqiao.voice import errors
from xuanqiao.voice.audio import sources
from xuanqiao.voice.audio import player as player_module
from xuanqiao.voice.audio.opus import PCM_FRAME_SIZE
from xuanqiao.voice.audio.player import AudioPlayer
from xuanqiao.voice.audio.player import SILENCE_FRAME
from xuanqiao.voice.audio.player import _scale_pcm


def test_scale_pcm_volume() -> None:
    pcm = b"\x00\x40" * 4  # four samples of 0x4000
    scaled = _scale_pcm(pcm, 0.5)
    assert scaled == b"\x00\x20" * 4
    assert _scale_pcm(pcm, 1.0) is pcm


def test_scale_pcm_clamps() -> None:
    pcm = b"\xff\x7f"  # 32767
    scaled = _scale_pcm(pcm, 2.0)
    assert scaled == b"\xff\x7f"


def test_silence_source_frame_count() -> None:
    source = sources.SilenceSource(seconds=0.1)

    async def collect() -> list[bytes]:
        return [frame async for frame in source]

    import asyncio

    frames = asyncio.run(collect())
    assert len(frames) == 5
    assert all(len(frame) == PCM_FRAME_SIZE for frame in frames)


def test_wav_source_converts_mono(tmp_path) -> None:
    path = tmp_path / "mono.wav"
    sample = b"\x01\x00"
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(48_000)
        handle.writeframes(sample * 1920)  # 40 ms, two frames

    async def collect() -> list[bytes]:
        return [frame async for frame in sources.WavFileSource(path)]

    import asyncio

    frames = asyncio.run(collect())
    assert len(frames) == 2
    assert all(len(frame) == PCM_FRAME_SIZE for frame in frames)
    # Mono samples are duplicated into both channels.
    assert frames[0] == (sample * 2) * 960


def test_wav_source_reads_stereo(tmp_path) -> None:
    path = tmp_path / "stereo.wav"
    frame = b"\x01\x00\x02\x00"
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(2)
        handle.setsampwidth(2)
        handle.setframerate(48_000)
        handle.writeframes(frame * 960)

    async def collect() -> list[bytes]:
        return [frame async for frame in sources.WavFileSource(path)]

    import asyncio

    frames = asyncio.run(collect())
    assert len(frames) == 1
    assert frames[0] == frame * 960


def test_wav_source_rejects_unsupported_rate(tmp_path) -> None:
    path = tmp_path / "bad.wav"
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as handle:
        handle.setnchannels(2)
        handle.setsampwidth(2)
        handle.setframerate(44_100)
        handle.writeframes(b"\x00\x00" * 4)
    path.write_bytes(buffer.getvalue())

    async def collect() -> list[bytes]:
        return [frame async for frame in sources.WavFileSource(path)]

    import asyncio

    with pytest.raises(errors.AudioCodecError):
        asyncio.run(collect())


class _FakeEncoder:
    def __init__(self) -> None:
        self.frames: list[bytes] = []

    def encode(self, pcm: bytes) -> bytes:
        self.frames.append(pcm)
        return b"opus"

    def close(self) -> None:
        pass


@pytest.mark.asyncio
async def test_player_encodes_and_sends_silence(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(player_module, "OpusEncoder", _FakeEncoder)
    sent: list[bytes] = []
    speaking: list[bool] = []

    async def send(frame: bytes) -> None:
        sent.append(frame)

    async def on_speaking(value: bool) -> None:
        speaking.append(value)

    audio_player = AudioPlayer(send, on_speaking=on_speaking)
    audio_player._encoder = _FakeEncoder()

    await audio_player.play(sources.SilenceSource(seconds=0.04))
    await audio_player.wait()

    assert sent[:2] == [b"opus", b"opus"]
    assert sent[-5:] == [SILENCE_FRAME] * 5
    assert speaking == [True, False]


@pytest.mark.asyncio
async def test_player_pause_resume(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(player_module, "OpusEncoder", _FakeEncoder)
    sent: list[bytes] = []

    async def send(frame: bytes) -> None:
        sent.append(frame)

    audio_player = AudioPlayer(send)
    audio_player._encoder = _FakeEncoder()
    await audio_player.pause()
    assert audio_player.is_paused

    task = __import__("asyncio").create_task(audio_player.play(sources.SilenceSource(seconds=0.02)))
    await task
    await __import__("asyncio").sleep(0.05)
    assert not sent

    await audio_player.resume()
    await audio_player.wait()
    assert sent
