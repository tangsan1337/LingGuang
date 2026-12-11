from __future__ import annotations

import pytest

from xuanqiao.voice import encryption
from xuanqiao.voice import errors
from xuanqiao.voice import rtp

KEY = bytes(range(32))


def _packet(payload: bytes = b"some opus data", sequence: int = 7) -> rtp.RTPPacket:
    return rtp.RTPPacket(sequence=sequence, timestamp=1920, ssrc=99, payload=payload)


@pytest.mark.parametrize("mode", list(encryption.EncryptionMode))
def test_encryption_round_trip(mode: encryption.EncryptionMode) -> None:
    pytest.importorskip("nacl" if mode is encryption.XCHACHA20_POLY1305_RTPSIZE else "cryptography")
    crypto = encryption.TransportEncryption(mode, KEY)
    packet = _packet()

    datagram = crypto.encrypt(packet)

    assert datagram.startswith(packet.build_header())
    assert datagram[-4:] == (0).to_bytes(4, "big")
    assert b"some opus data" not in datagram

    parsed = rtp.parse_rtp(datagram)
    body = crypto.decrypt(parsed)
    assert body == b"some opus data"


@pytest.mark.parametrize("mode", list(encryption.EncryptionMode))
def test_nonce_increments_and_is_appended(mode: encryption.EncryptionMode) -> None:
    pytest.importorskip("nacl" if mode is encryption.XCHACHA20_POLY1305_RTPSIZE else "cryptography")
    crypto = encryption.TransportEncryption(mode, KEY)

    first = crypto.encrypt(_packet(sequence=1))
    second = crypto.encrypt(_packet(sequence=2))

    assert first[-4:] == (0).to_bytes(4, "big")
    assert second[-4:] == (1).to_bytes(4, "big")


@pytest.mark.parametrize("mode", list(encryption.EncryptionMode))
def test_tampering_is_rejected(mode: encryption.EncryptionMode) -> None:
    pytest.importorskip("nacl" if mode is encryption.XCHACHA20_POLY1305_RTPSIZE else "cryptography")
    crypto = encryption.TransportEncryption(mode, KEY)
    datagram = bytearray(crypto.encrypt(_packet()))
    datagram[13] ^= 0xFF

    with pytest.raises(errors.EncryptionError):
        crypto.decrypt(rtp.parse_rtp(bytes(datagram)))


def test_negotiates_aes_preferred() -> None:
    assert (
        encryption.negotiate_mode(["aead_xchacha20_poly1305_rtpsize", "aead_aes256_gcm_rtpsize"])
        is encryption.AES256_GCM_RTPSIZE
    )


def test_negotiates_xchacha_fallback() -> None:
    assert (
        encryption.negotiate_mode(["xsalsa20_poly1305", "aead_xchacha20_poly1305_rtpsize"])
        is encryption.XCHACHA20_POLY1305_RTPSIZE
    )


def test_negotiation_rejects_deprecated_modes() -> None:
    with pytest.raises(errors.EncryptionError):
        encryption.negotiate_mode(["xsalsa20_poly1305"])


def test_negotiation_respects_preference_and_rejects_unknown() -> None:
    assert (
        encryption.negotiate_mode(
            ["aead_xchacha20_poly1305_rtpsize", "aead_aes256_gcm_rtpsize"],
            preferred=encryption.XCHACHA20_POLY1305_RTPSIZE,
        )
        is encryption.XCHACHA20_POLY1305_RTPSIZE
    )

    with pytest.raises(errors.EncryptionError):
        encryption.negotiate_mode(["aead_xchacha20_poly1305_rtpsize"], preferred=encryption.AES256_GCM_RTPSIZE)


def test_rejects_wrong_key_length() -> None:
    with pytest.raises(errors.EncryptionError):
        encryption.TransportEncryption(encryption.XCHACHA20_POLY1305_RTPSIZE, b"short")
