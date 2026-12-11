# Copyright (c) 2026-present, XuanQiao contributors
# SPDX-License-Identifier: MIT

"""Discord transport encryption (AEAD) for RTP voice packets.

This module implements the two non-deprecated transport encryption modes that
Discord currently offers:

``aead_aes256_gcm_rtpsize``
    AES-256-GCM with a 12-byte nonce and a 4-byte nonce suffix appended to each
    packet. Preferred by Discord when the host CPU supports AES-GCM.

``aead_xchacha20_poly1305_rtpsize``
    XChaCha20-Poly1305 with a 24-byte nonce and a 4-byte nonce suffix appended
    to each packet. Required to be supported by every client.

For both modes the RTP header (including the CSRC list and the extension
preamble) is used as AEAD associated data and the nonce suffix is a 32-bit
big-endian counter. This mirrors the behaviour of the reference
implementations and the SRTP "rtpsize" profile.

!!! warning
    This is *transport* encryption between the client and Discord's SFU. It is
    not DAVE end-to-end encryption; DAVE is implemented separately in
    :mod:`xuanqiao.voice.dave`.
"""

from __future__ import annotations

__all__: tuple[str, ...] = (
    "AES256_GCM_RTPSIZE",
    "XCHACHA20_POLY1305_RTPSIZE",
    "EncryptionMode",
    "TransportEncryption",
    "negotiate_mode",
)

import enum
import typing

from xuanqiao.voice import errors
from xuanqiao.voice import rtp

if typing.TYPE_CHECKING:
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    from nacl.secret import Aead


class EncryptionMode(enum.Enum):
    """Supported Discord transport encryption modes."""

    AES256_GCM_RTPSIZE = "aead_aes256_gcm_rtpsize"
    XCHACHA20_POLY1305_RTPSIZE = "aead_xchacha20_poly1305_rtpsize"

    @property
    def key_length(self) -> int:
        """Required key length in bytes."""
        return 32

    @property
    def nonce_length(self) -> int:
        """Full AEAD nonce length in bytes."""
        return 12 if self is EncryptionMode.AES256_GCM_RTPSIZE else 24

    @classmethod
    def from_string(cls, value: str) -> EncryptionMode:
        """Parse a Discord encryption mode name."""
        try:
            return cls(value)
        except ValueError:
            msg = f"unsupported or deprecated encryption mode {value!r}"
            raise errors.EncryptionError(msg) from None


AES256_GCM_RTPSIZE = EncryptionMode.AES256_GCM_RTPSIZE
XCHACHA20_POLY1305_RTPSIZE = EncryptionMode.XCHACHA20_POLY1305_RTPSIZE

#: Preference order used when negotiating with the voice server.
_PREFERENCE: tuple[EncryptionMode, ...] = (EncryptionMode.AES256_GCM_RTPSIZE, EncryptionMode.XCHACHA20_POLY1305_RTPSIZE)


def negotiate_mode(available: typing.Iterable[str], *, preferred: EncryptionMode | None = None) -> EncryptionMode:
    """Pick the best mutually supported encryption mode.

    Parameters
    ----------
    available:
        The ``modes`` list sent by Discord in the voice gateway ``Ready``
        payload.
    preferred:
        An optional mode to force. It must be present in ``available``.

    Raises
    ------
    EncryptionError
        If no supported mode is available.
    """
    parsed = {mode for value in available if (mode := _try_parse(value)) is not None}
    if preferred is not None:
        if preferred not in parsed:
            msg = f"requested encryption mode {preferred.value!r} is not offered by Discord"
            raise errors.EncryptionError(msg)
        return preferred

    for mode in _PREFERENCE:
        if mode in parsed:
            return mode

    msg = f"none of Discord's offered encryption modes are supported: {sorted(available)!r}"
    raise errors.EncryptionError(msg)


def _try_parse(value: str) -> EncryptionMode | None:
    try:
        return EncryptionMode(value)
    except ValueError:
        return None


class TransportEncryption:
    """Encrypts and decrypts RTP packets for one voice session.

    A single instance is used for the lifetime of a UDP session. The nonce
    counter is per-sender and must only be used with one key, which is
    guaranteed because a fresh key is issued for every voice session.
    """

    __slots__ = ("_cipher", "_counter", "_mode")

    def __init__(self, mode: EncryptionMode, secret_key: bytes) -> None:
        if len(secret_key) != mode.key_length:
            msg = f"{mode.value} expects a {mode.key_length}-byte key, got {len(secret_key)}"
            raise errors.EncryptionError(msg)

        self._mode = mode
        self._cipher = _create_cipher(mode, secret_key)
        self._counter = 0

    @property
    def mode(self) -> EncryptionMode:
        """The negotiated encryption mode."""
        return self._mode

    @property
    def nonce(self) -> int:
        """The next outbound nonce counter."""
        return self._counter

    def encrypt(self, packet: rtp.RTPPacket) -> bytes:
        """Encrypt a complete RTP packet and return the datagram to send."""
        if self._counter > 0xFFFFFFFF:
            # Discord says the counter is 32-bit; wrapping is allowed by the
            # protocol, but a key must never be reused with the same nonce.
            msg = "outbound RTP nonce counter exhausted; the voice session must be re-keyed"
            raise errors.EncryptionError(msg)

        header = packet.build_header()
        body = packet.payload
        suffix = self._counter.to_bytes(4, "big")
        nonce = suffix.ljust(self._mode.nonce_length, b"\x00")
        self._counter += 1
        ciphertext = self._cipher.encrypt(nonce, body, header)
        return header + ciphertext + suffix

    def decrypt(self, packet: rtp.RTPPacket) -> bytes:
        """Decrypt an RTP packet and return the plaintext body.

        The returned bytes still contain the RTP extension data (if any) before
        the Opus frame. Use :attr:`xuanqiao.voice.rtp.RTPPacket.extension_length`
        to split them.
        """
        if len(packet.payload) < 4:
            msg = "encrypted RTP payload is too short to contain a nonce suffix"
            raise errors.EncryptionError(msg)

        header = packet.build_header()
        suffix = packet.payload[-4:]
        body = packet.payload[:-4]
        nonce = suffix.ljust(self._mode.nonce_length, b"\x00")
        try:
            return self._cipher.decrypt(nonce, body, header)
        except Exception as exc:
            msg = f"failed to decrypt RTP packet: {exc}"
            raise errors.EncryptionError(msg) from exc


class _Cipher(typing.Protocol):
    def encrypt(self, nonce: bytes, data: bytes, associated_data: bytes) -> bytes: ...

    def decrypt(self, nonce: bytes, data: bytes, associated_data: bytes) -> bytes: ...


class _AesGcmCipher:
    __slots__ = ("_cipher",)

    def __init__(self, key: bytes) -> None:
        try:
            from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        except ImportError as exc:  # pragma: no cover - depends on environment
            msg = (
                "aead_aes256_gcm_rtpsize requires the 'cryptography' package. "
                "Install it with `pip install xuanqiao[voice]`."
            )
            raise errors.EncryptionError(msg) from exc

        self._cipher: AESGCM = AESGCM(key)

    def encrypt(self, nonce: bytes, data: bytes, associated_data: bytes) -> bytes:
        return self._cipher.encrypt(nonce, data, associated_data)

    def decrypt(self, nonce: bytes, data: bytes, associated_data: bytes) -> bytes:
        return self._cipher.decrypt(nonce, data, associated_data)


class _XChaChaCipher:
    __slots__ = ("_cipher",)

    def __init__(self, key: bytes) -> None:
        try:
            from nacl.secret import Aead
        except ImportError as exc:  # pragma: no cover - depends on environment
            msg = (
                "aead_xchacha20_poly1305_rtpsize requires the 'pynacl' package. "
                "Install it with `pip install xuanqiao[voice]`."
            )
            raise errors.EncryptionError(msg) from exc

        self._cipher: Aead = Aead(key)

    def encrypt(self, nonce: bytes, data: bytes, associated_data: bytes) -> bytes:
        return self._cipher.encrypt(data, associated_data, nonce).ciphertext

    def decrypt(self, nonce: bytes, data: bytes, associated_data: bytes) -> bytes:
        return self._cipher.decrypt(data, associated_data, nonce)


def _create_cipher(mode: EncryptionMode, key: bytes) -> _Cipher:
    if mode is EncryptionMode.AES256_GCM_RTPSIZE:
        return _AesGcmCipher(key)
    return _XChaChaCipher(key)
