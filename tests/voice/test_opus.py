from __future__ import annotations

import pytest

from xuanqiao.voice import audio
from xuanqiao.voice.audio import opus


@pytest.mark.skipif(not opus.opus_available(), reason="libopus is not installed")
def test_opus_encode_decode_round_trip() -> None:
    encoder = audio.OpusEncoder()
    decoder = audio.OpusDecoder()
    try:
        pcm = b"\x00\x00" * (audio.opus.FRAME_SIZE * audio.opus.CHANNELS)
        packet = encoder.encode(pcm)
        assert 0 < len(packet) < 4000

        decoded = decoder.decode(packet)
        assert len(decoded) == audio.PCM_FRAME_SIZE
    finally:
        decoder.close()
        encoder.close()


@pytest.mark.skipif(not opus.opus_available(), reason="libopus is not installed")
def test_opus_decoder_packet_loss_concealment() -> None:
    decoder = audio.OpusDecoder()
    try:
        pcm = decoder.decode_loss()
        assert len(pcm) == audio.PCM_FRAME_SIZE
    finally:
        decoder.close()


def test_opus_encoder_rejects_wrong_frame_size() -> None:
    if not opus.opus_available():
        pytest.skip("libopus is not installed")
    encoder = audio.OpusEncoder()
    try:
        with pytest.raises(Exception):
            encoder.encode(b"\x00" * 10)
    finally:
        encoder.close()
