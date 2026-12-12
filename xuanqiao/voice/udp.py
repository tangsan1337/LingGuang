# Copyright (c) 2026-present, TangSan
# SPDX-License-Identifier: MIT

"""Asynchronous UDP transport for Discord voice.

The voice UDP socket is used for three things:

1. IP discovery (NAT traversal) via a 74-byte request/response exchange.
2. Sending and receiving RTP audio datagrams.
3. UDP keep-alives (8-byte datagrams carrying a little-endian counter).

The implementation is intentionally independent from the voice gateway and the
audio engine so that it can be tested and reused in isolation.
"""

from __future__ import annotations

__all__: tuple[str, ...] = ("VoiceUDP",)

import asyncio
import contextlib
import logging
import struct
import time
import typing

from xuanqiao.voice import errors

_LOGGER: typing.Final[logging.Logger] = logging.getLogger("xuanqiao.voice.udp")

_DISCOVERY_REQUEST = 0x1
_DISCOVERY_RESPONSE = 0x2
_DISCOVERY_LENGTH = 70
_DISCOVERY_PACKET_SIZE = 74
_KEEPALIVE_SIZE = 8


class _DatagramProtocol(asyncio.DatagramProtocol):
    __slots__ = ("_owner",)

    def __init__(self, owner: VoiceUDP) -> None:
        self._owner = owner

    def connection_made(self, transport: asyncio.BaseTransport) -> None:
        self._owner._attach(typing.cast("asyncio.DatagramTransport", transport))  # noqa: SLF001

    def datagram_received(self, data: bytes, _addr: tuple[str, int]) -> None:
        self._owner._on_datagram(data, _addr)  # noqa: SLF001

    def error_received(self, exc: Exception) -> None:
        self._owner._on_error(exc)  # noqa: SLF001

    def connection_lost(self, exc: Exception | None) -> None:
        self._owner._on_connection_lost(exc)  # noqa: SLF001


class VoiceUDP:
    """A connected UDP socket for one Discord voice session."""

    __slots__ = (
        "_closed",
        "_closed_event",
        "_keepalive_counter",
        "_keepalive_task",
        "_last_keepalive_ack",
        "_latency",
        "_loop",
        "_pending_keepalives",
        "_protocol",
        "_queue",
        "_transport",
        "remote",
    )

    def __init__(self, loop: asyncio.AbstractEventLoop, remote: tuple[str, int]) -> None:
        self._loop = loop
        self.remote = remote
        self._transport: asyncio.DatagramTransport | None = None
        self._protocol: _DatagramProtocol | None = None
        self._queue: asyncio.Queue[bytes] = asyncio.Queue(maxsize=1024)
        self._closed = False
        self._closed_event = asyncio.Event()
        self._keepalive_task: asyncio.Task[None] | None = None
        self._keepalive_counter = 0
        self._pending_keepalives: dict[int, float] = {}
        self._last_keepalive_ack: float | None = None
        self._latency: float | None = None

    @classmethod
    async def create(cls, host: str, port: int) -> VoiceUDP:
        """Open a UDP socket connected to ``host:port``."""
        loop = asyncio.get_running_loop()
        self = cls(loop, (host, port))
        transport, _ = await loop.create_datagram_endpoint(lambda: _DatagramProtocol(self), remote_addr=(host, port))
        self._transport = transport
        return self

    @property
    def is_closed(self) -> bool:
        """Whether the socket has been closed."""
        return self._closed

    @property
    def latency(self) -> float | None:
        """Last measured UDP round-trip latency in seconds, if known."""
        return self._latency

    def _attach(self, transport: asyncio.DatagramTransport) -> None:
        self._transport = transport

    def _on_datagram(self, data: bytes, _addr: tuple[str, int]) -> None:
        if len(data) == _KEEPALIVE_SIZE:
            counter = struct.unpack_from("<I", data)[0]
            sent_at = self._pending_keepalives.pop(counter, None)
            if sent_at is not None:
                self._latency = time.monotonic() - sent_at
                self._last_keepalive_ack = self._latency
            return

        if self._closed:
            return

        try:
            self._queue.put_nowait(data)
        except asyncio.QueueFull:
            _LOGGER.warning("dropping voice UDP datagram: receive queue is full")

    def _on_error(self, exc: Exception) -> None:
        _LOGGER.debug("voice UDP error: %s", exc)

    def _on_connection_lost(self, exc: Exception | None) -> None:
        self._closed = True
        self._closed_event.set()
        if exc is not None:
            _LOGGER.debug("voice UDP connection lost: %s", exc)
        self._queue.put_nowait(b"") if not self._queue.full() else None

    async def discover_ip(self, ssrc: int, *, timeout: float = 5.0) -> tuple[str, int]:
        """Run Discord's UDP IP discovery exchange.

        Parameters
        ----------
        ssrc:
            The synchronisation source assigned by the voice gateway.
        timeout:
            Maximum time to wait for the discovery response.

        Returns
        -------
        tuple[str, int]
            The externally visible IP address and UDP port.

        Raises
        ------
        IPDiscoveryError
            If the exchange times out or the response is malformed.
        """
        packet = bytearray(_DISCOVERY_PACKET_SIZE)
        struct.pack_into(">H", packet, 0, _DISCOVERY_REQUEST)
        struct.pack_into(">H", packet, 2, _DISCOVERY_LENGTH)
        struct.pack_into(">I", packet, 4, ssrc)
        await self.send(bytes(packet))

        deadline = asyncio.get_running_loop().time() + timeout
        while True:
            remaining = deadline - asyncio.get_running_loop().time()
            if remaining <= 0:
                msg = "timed out waiting for the UDP IP discovery response"
                raise errors.IPDiscoveryError(msg)

            try:
                data = await asyncio.wait_for(self._queue.get(), remaining)
            except TimeoutError:
                msg = "timed out waiting for the UDP IP discovery response"
                raise errors.IPDiscoveryError(msg) from None

            if len(data) != _DISCOVERY_PACKET_SIZE:
                continue

            kind, length, response_ssrc = struct.unpack_from(">HHI", data)
            if kind != _DISCOVERY_RESPONSE or length != _DISCOVERY_LENGTH or response_ssrc != ssrc:
                continue

            address_bytes = data[8:72]
            terminator = address_bytes.find(b"\x00")
            if terminator < 0:
                msg = "IP discovery response did not contain a null-terminated address"
                raise errors.IPDiscoveryError(msg)

            try:
                address = address_bytes[:terminator].decode("ascii")
            except UnicodeDecodeError as exc:
                msg = "IP discovery response contained a non-ASCII address"
                raise errors.IPDiscoveryError(msg) from exc

            port = struct.unpack_from(">H", data, 72)[0]
            return address, port

    async def send(self, data: bytes) -> None:
        """Send a datagram to the voice server."""
        if self._closed or self._transport is None:
            msg = "cannot send on a closed voice UDP socket"
            raise errors.VoiceConnectionError(msg)
        self._transport.sendto(data)

    async def receive(self) -> bytes:
        """Wait for and return the next non-keepalive datagram."""
        if self._closed and self._queue.empty():
            msg = "voice UDP socket is closed"
            raise errors.VoiceConnectionError(msg)
        return await self._queue.get()

    def packets(self) -> typing.AsyncIterator[bytes]:
        """Iterate over received datagrams until the socket is closed."""
        return self._packets()

    async def _packets(self) -> typing.AsyncIterator[bytes]:
        while not self._closed or not self._queue.empty():
            data = await self.receive()
            if not data:
                return
            yield data

    def start_keepalive(self, interval: float = 5.0) -> None:
        """Start sending UDP keep-alives every ``interval`` seconds."""
        if self._keepalive_task is None or self._keepalive_task.done():
            self._keepalive_task = self._loop.create_task(self._keepalive_loop(interval))

    async def _keepalive_loop(self, interval: float) -> None:
        try:
            while not self._closed:
                packet = struct.pack("<II", self._keepalive_counter, 0)
                self._pending_keepalives[self._keepalive_counter] = time.monotonic()
                self._keepalive_counter = (self._keepalive_counter + 1) & 0xFFFFFFFF
                # Bound the amount of in-flight keep-alive tracking.
                if len(self._pending_keepalives) > 64:
                    oldest = min(self._pending_keepalives)
                    del self._pending_keepalives[oldest]
                await self.send(packet)
                await asyncio.sleep(interval)
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # pragma: no cover - defensive
            _LOGGER.debug("voice UDP keep-alive loop stopped: %s", exc)

    async def close(self) -> None:
        """Stop keep-alives and close the socket.

        On the proactor event loop a datagram transport only releases its socket
        once the pending overlapped operations complete, so wait for
        ``connection_lost`` instead of returning with the socket still open.
        """
        self._closed = True
        if self._keepalive_task is not None:
            self._keepalive_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._keepalive_task
            self._keepalive_task = None
        if self._transport is not None:
            transport, self._transport = self._transport, None
            transport.close()
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(self._closed_event.wait(), 1.0)

    async def __aenter__(self) -> typing.Self:
        return self

    async def __aexit__(self, *_: object) -> None:
        await self.close()
