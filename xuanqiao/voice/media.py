# Copyright (c) 2026-present, XuanQiao contributors
# SPDX-License-Identifier: MIT

"""RTP media plane for a voice connection.

This module owns the UDP socket, transport encryption, RTP sequence/timestamp
state and DAVE media encryption. It has no knowledge of the gateway WebSocket
beyond the small DAVE accessor callbacks supplied by the connection.
"""

from __future__ import annotations

__all__: tuple[str, ...] = ("VoiceMedia",)

import asyncio
import contextlib
import logging
import typing

from xuanqiao.voice import encryption as encryption_module
from xuanqiao.voice import errors
from xuanqiao.voice import rtp
from xuanqiao.voice import udp

if typing.TYPE_CHECKING:
    from xuanqiao.voice.dave import DaveBackend

_LOGGER: typing.Final[logging.Logger] = logging.getLogger("xuanqiao.voice.media")

_TIMESTAMP_STEP = 960
_SILENCE_FRAME = b"\xf8\xff\xfe"


class VoiceMedia:
    """The UDP/RTP media plane for one voice session."""

    __slots__ = (
        "_closed",
        "_dave",
        "_dave_downgraded",
        "_dave_version",
        "_encryption",
        "_receive_task",
        "_seq",
        "_ssrc",
        "_ssrc_to_user",
        "_timestamp",
        "_udp",
        "_user_to_ssrc",
    )

    def __init__(self, *, ssrc: int) -> None:
        self._ssrc = ssrc
        self._seq = 0
        self._timestamp = 0
        self._udp: udp.VoiceUDP | None = None
        self._encryption: encryption_module.TransportEncryption | None = None
        self._ssrc_to_user: dict[int, int] = {}
        self._user_to_ssrc: dict[int, int] = {}
        self._dave: DaveBackend | None = None
        self._dave_version = 0
        self._dave_downgraded = False
        self._receive_task: asyncio.Task[None] | None = None
        self._closed = False

    @property
    def ssrc(self) -> int:
        return self._ssrc

    @property
    def udp(self) -> udp.VoiceUDP | None:
        return self._udp

    @property
    def encryption(self) -> encryption_module.TransportEncryption | None:
        return self._encryption

    @property
    def dave(self) -> DaveBackend | None:
        return self._dave

    @property
    def is_open(self) -> bool:
        return self._udp is not None and not self._closed

    async def open(self, host: str, port: int, *, timeout: float = 5.0) -> tuple[str, int]:
        """Open the UDP socket and perform IP discovery."""
        self._udp = await udp.VoiceUDP.create(host, port)
        self._udp.start_keepalive()
        try:
            return await self._udp.discover_ip(self._ssrc, timeout=timeout)
        except Exception:
            await self._udp.close()
            self._udp = None
            raise

    def configure_encryption(self, mode: encryption_module.EncryptionMode, secret_key: bytes) -> None:
        """Install transport encryption once the session description arrives."""
        self._encryption = encryption_module.TransportEncryption(mode, secret_key)

    def bind_dave(self, backend: DaveBackend | None, *, protocol_version: int, downgraded: bool = False) -> None:
        """Attach the DAVE control session to the media plane."""
        self._dave = backend
        self._dave_version = protocol_version
        self._dave_downgraded = downgraded

    def update_dave_state(self, backend: DaveBackend | None, *, protocol_version: int, downgraded: bool) -> None:
        """Update DAVE state after a transition."""
        self.bind_dave(backend, protocol_version=protocol_version, downgraded=downgraded)

    def map_ssrc(self, ssrc: int, user_id: int) -> None:
        """Associate a remote SSRC with a user ID."""
        self._ssrc_to_user[ssrc] = user_id
        self._user_to_ssrc[user_id] = ssrc

    def unmap_user(self, user_id: int) -> None:
        """Remove a user's SSRC mapping."""
        ssrc = self._user_to_ssrc.pop(user_id, None)
        if ssrc is not None:
            self._ssrc_to_user.pop(ssrc, None)

    @property
    def user_to_ssrc(self) -> typing.Mapping[int, int]:
        """A read-only view of the user ID to SSRC map."""
        return self._user_to_ssrc

    async def send_audio(self, opus_frame: bytes) -> None:
        """Encrypt and send one Opus frame as an RTP datagram."""
        if self._closed or self._udp is None or self._encryption is None:
            msg = "voice media plane is not ready"
            raise errors.VoiceStateError(msg)

        frame = self._protect_frame(opus_frame)
        if frame is None:
            return

        packet = rtp.RTPPacket(sequence=self._seq, timestamp=self._timestamp, ssrc=self._ssrc, payload=frame)
        datagram = self._encryption.encrypt(packet)
        await self._udp.send(datagram)

        self._seq = (self._seq + 1) & 0xFFFF
        self._timestamp = (self._timestamp + _TIMESTAMP_STEP) & 0xFFFFFFFF

    def _protect_frame(self, opus_frame: bytes) -> bytes | None:
        if opus_frame == _SILENCE_FRAME or self._dave_version <= 0 or self._dave_downgraded:
            return opus_frame

        dave = self._dave
        if dave is None:
            # E2EE is required; dropping the frame is the only safe option.
            _LOGGER.warning("dropping an audio frame because DAVE is unavailable")
            return None
        if not dave.ready or not dave.can_encrypt:
            # Waiting for an MLS transition. Never send plaintext on an E2EE call.
            return None
        try:
            return dave.encrypt_opus(opus_frame)
        except Exception as exc:
            _LOGGER.warning("dropping an audio frame that DAVE could not encrypt: %s", exc)
            return None

    def start_receive(
        self,
        on_frame: typing.Callable[[int, bytes], None],
        *,
        on_error: typing.Callable[[BaseException], None] | None = None,
    ) -> None:
        """Start the UDP receive loop."""
        if self._receive_task is not None and not self._receive_task.done():
            return
        self._receive_task = asyncio.create_task(
            self._receive_loop(on_frame, on_error), name="xuanqiao-voice-media-receive"
        )

    async def _receive_loop(  # noqa: PLR0912
        self, on_frame: typing.Callable[[int, bytes], None], on_error: typing.Callable[[BaseException], None] | None
    ) -> None:
        udp_socket = self._udp
        encryption = self._encryption
        if udp_socket is None or encryption is None:
            return
        try:
            async for datagram in udp_socket.packets():
                try:
                    packet = rtp.parse_rtp(datagram)
                    body = encryption.decrypt(packet)
                except errors.VoiceConnectionError as exc:
                    if on_error is not None:
                        on_error(exc)
                    continue

                if packet.extension_length:
                    body = body[packet.extension_length :]

                user_id = self._ssrc_to_user.get(packet.ssrc)
                if user_id is None:
                    continue
                if user_id == 0:
                    continue

                if self._dave_version > 0 and not self._dave_downgraded:
                    dave = self._dave
                    if dave is None:
                        continue
                    try:
                        can_decrypt = dave.ready and (dave.can_encrypt or dave.can_passthrough(user_id))
                    except Exception:
                        can_decrypt = False
                    if not can_decrypt:
                        # The MLS group is transitioning; discard rather than
                        # decoding ciphertext as Opus.
                        continue
                    try:
                        body = dave.decrypt(user_id, body)
                    except Exception as exc:
                        if on_error is not None:
                            on_error(exc)
                        continue

                try:
                    on_frame(user_id, body)
                except Exception:
                    _LOGGER.exception("voice audio callback raised")
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # pragma: no cover - network failure path
            if on_error is not None:
                on_error(exc)
            _LOGGER.debug("voice media receive loop stopped: %s", exc)

    async def close(self) -> None:
        """Stop receiving and close the UDP socket."""
        if self._closed:
            return
        self._closed = True
        if self._receive_task is not None:
            self._receive_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._receive_task
            self._receive_task = None
        if self._udp is not None:
            await self._udp.close()
            self._udp = None
