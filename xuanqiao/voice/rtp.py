# Copyright (c) 2026-present, XuanQiao contributors
# SPDX-License-Identifier: MIT

"""RTP packet parsing and serialisation for Discord voice.

Discord voice uses a reduced RTP header (version 2, payload type 120) carrying
Opus audio. Transport encryption operates on the complete RTP packet, with the
RTP header authenticated as associated data. The header length therefore has to
be computed exactly: fixed header, CSRC list and, when present, the extension
preamble.

References
----------
- RFC 3550, section 5.1 (RTP fixed header)
- https://discord.com/developers/docs/topics/voice-connections
"""

from __future__ import annotations

__all__: tuple[str, ...] = ("RTP_HEADER_SIZE", "RTPPacket", "parse_rtp")

import dataclasses
import struct

from xuanqiao.voice import errors

#: Size of the fixed RTP header in bytes.
RTP_HEADER_SIZE: int = 12

#: Discord's Opus payload type.
OPUS_PAYLOAD_TYPE: int = 0x78

_VERSION_FLAGS: int = 0x80

_MAX_SEQUENCE: int = (1 << 16) - 1
_MAX_UINT32: int = (1 << 32) - 1


@dataclasses.dataclass(frozen=True, slots=True)
class RTPPacket:
    """An immutable RTP packet.

    Parameters
    ----------
    sequence:
        16-bit RTP sequence number.
    timestamp:
        32-bit RTP timestamp, incremented by 960 per 20ms Opus frame at 48kHz.
    ssrc:
        Synchronisation source identifier for the sender.
    payload:
        The (already transport-encrypted) payload, including the AEAD tag.
    payload_type:
        RTP payload type. Discord uses ``120`` (``0x78``) for Opus.
    marker:
        Whether the marker bit is set.
    csrc:
        Contributing source identifiers.
    extension_profile:
        The 16-bit RTP extension profile identifier, if an extension is used.
    extension_length:
        Length in bytes of the RTP extension data. Discord encrypts this data as
        part of the payload while only authenticating the extension preamble.
    """

    sequence: int
    timestamp: int
    ssrc: int
    payload: bytes
    payload_type: int = OPUS_PAYLOAD_TYPE
    marker: bool = False
    csrc: tuple[int, ...] = ()
    extension_profile: int | None = None
    extension_length: int = 0

    def __post_init__(self) -> None:
        if not 0 <= self.sequence <= _MAX_SEQUENCE:
            msg = f"sequence must fit in 16 bits, got {self.sequence}"
            raise ValueError(msg)
        if not 0 <= self.timestamp <= _MAX_UINT32:
            msg = f"timestamp must fit in 32 bits, got {self.timestamp}"
            raise ValueError(msg)
        if not 0 <= self.ssrc <= _MAX_UINT32:
            msg = f"ssrc must fit in 32 bits, got {self.ssrc}"
            raise ValueError(msg)
        if len(self.csrc) > 15:
            msg = f"at most 15 CSRC entries are supported, got {len(self.csrc)}"
            raise ValueError(msg)
        if self.extension_profile is None and self.extension_length:
            msg = "extension_length requires extension_profile"
            raise ValueError(msg)
        if self.extension_length % 4:
            msg = "extension_length must be a multiple of 4 bytes"
            raise ValueError(msg)

    @property
    def header_length(self) -> int:
        """Length in bytes of the plaintext (authenticated) RTP header."""
        length = RTP_HEADER_SIZE + (4 * len(self.csrc))
        if self.extension_profile is not None:
            # Extension preamble: 16-bit profile + 16-bit length in 32-bit words.
            length += 4
        return length

    def build_header(self) -> bytes:
        """Build the plaintext RTP header."""
        first = _VERSION_FLAGS | (len(self.csrc) & 0x0F)
        if self.extension_profile is not None:
            first |= 0x10

        second = self.payload_type & 0x7F
        if self.marker:
            second |= 0x80

        header = bytearray(struct.pack(">BBHII", first, second, self.sequence, self.timestamp, self.ssrc))
        for csrc in self.csrc:
            header += struct.pack(">I", csrc)
        if self.extension_profile is not None:
            header += struct.pack(">HH", self.extension_profile, self.extension_length // 4)
        return bytes(header)

    def with_payload(self, payload: bytes) -> RTPPacket:
        """Return a copy of this packet with different payload bytes."""
        return dataclasses.replace(self, payload=payload)

    def to_bytes(self) -> bytes:
        """Serialise this packet with a cleartext header and body."""
        return self.build_header() + self.payload


def parse_rtp(data: bytes) -> RTPPacket:
    """Parse an RTP packet.

    Parameters
    ----------
    data:
        Raw bytes received over UDP.

    Returns
    -------
    RTPPacket
        The parsed packet. ``payload`` contains everything after the
        authenticated header, including any encrypted extension data.

    Raises
    ------
    RTPError
        If the packet is too short, uses an unsupported RTP version or is
        otherwise malformed.
    """
    if len(data) < RTP_HEADER_SIZE:
        msg = f"RTP packet is too short: {len(data)} bytes"
        raise errors.RTPError(msg)

    first, second, sequence, timestamp, ssrc = struct.unpack_from(">BBHII", data)
    version = first >> 6
    if version != 2:
        msg = f"unsupported RTP version {version}"
        raise errors.RTPError(msg)

    offset = RTP_HEADER_SIZE
    csrc_count = first & 0x0F
    header_end = offset + (4 * csrc_count)
    if len(data) < header_end:
        msg = "RTP packet is truncated inside the CSRC list"
        raise errors.RTPError(msg)

    csrc = tuple(struct.unpack_from(">I", data, offset + (4 * index))[0] for index in range(csrc_count))
    offset = header_end

    extension_profile: int | None = None
    extension_words = 0
    if first & 0x10:
        if len(data) < offset + 4:
            msg = "RTP packet is truncated inside the extension preamble"
            raise errors.RTPError(msg)
        extension_profile, extension_words = struct.unpack_from(">HH", data, offset)
        offset += 4

    payload = data[offset:]
    return RTPPacket(
        sequence=sequence,
        timestamp=timestamp,
        ssrc=ssrc,
        payload=payload,
        payload_type=second & 0x7F,
        marker=bool(second & 0x80),
        csrc=csrc,
        extension_profile=extension_profile,
        extension_length=extension_words * 4,
    )
