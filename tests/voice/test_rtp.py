from __future__ import annotations

import pytest

from xuanqiao.voice import errors
from xuanqiao.voice import rtp


def test_rtp_round_trip_without_extensions() -> None:
    packet = rtp.RTPPacket(sequence=1234, timestamp=5678, ssrc=42, payload=b"opus-data")
    data = packet.to_bytes()

    parsed = rtp.parse_rtp(data)

    assert parsed.sequence == 1234
    assert parsed.timestamp == 5678
    assert parsed.ssrc == 42
    assert parsed.payload == b"opus-data"
    assert parsed.payload_type == rtp.OPUS_PAYLOAD_TYPE
    assert parsed.header_length == 12


def test_rtp_header_layout() -> None:
    packet = rtp.RTPPacket(sequence=0x1234, timestamp=0xDEADBEEF, ssrc=0x01020304, payload=b"x")
    assert packet.build_header() == bytes.fromhex("807812 34deadbeef 01020304".replace(" ", ""))


def test_rtp_csrc_and_extension_length() -> None:
    packet = rtp.RTPPacket(
        sequence=1, timestamp=2, ssrc=3, payload=b"body", csrc=(10, 11), extension_profile=0xBEDE, extension_length=8
    )
    parsed = rtp.parse_rtp(packet.to_bytes())

    assert parsed.csrc == (10, 11)
    assert parsed.extension_profile == 0xBEDE
    assert parsed.extension_length == 8
    assert parsed.header_length == 12 + 8 + 4
    assert parsed.payload == b"body"


def test_rtp_rejects_truncated_packets() -> None:
    with pytest.raises(errors.RTPError):
        rtp.parse_rtp(b"\x80\x78")

    # CC=1 requires a 16-byte header, but only 12 bytes are present.
    with pytest.raises(errors.RTPError):
        rtp.parse_rtp(b"\x81\x78" + b"\x00" * 10)


def test_rtp_rejects_wrong_version() -> None:
    with pytest.raises(errors.RTPError):
        rtp.parse_rtp(b"\x40\x78" + b"\x00" * 10)


def test_rtp_validates_fields() -> None:
    with pytest.raises(ValueError):
        rtp.RTPPacket(sequence=1 << 16, timestamp=0, ssrc=0, payload=b"")
    with pytest.raises(ValueError):
        rtp.RTPPacket(sequence=0, timestamp=0, ssrc=0, payload=b"", csrc=tuple(range(16)))
