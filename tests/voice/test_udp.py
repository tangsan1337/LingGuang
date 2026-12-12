from __future__ import annotations

import asyncio
import struct

import pytest

from xuanqiao.voice import errors
from xuanqiao.voice import udp


class _DiscoveryServer(asyncio.DatagramProtocol):
    def __init__(self, port_holder: list[int]) -> None:
        self.port_holder = port_holder
        self.transport: asyncio.DatagramTransport | None = None

    def connection_made(self, transport: asyncio.BaseTransport) -> None:
        self.transport = transport  # type: ignore[assignment]
        self.port_holder.append(transport.get_extra_info("sockname")[1])

    def datagram_received(self, data: bytes, addr: tuple[str, int]) -> None:
        assert len(data) == 74
        kind, length, ssrc = struct.unpack_from(">HHI", data)
        assert kind == 1
        assert length == 70
        response = bytearray(74)
        struct.pack_into(">HHI", response, 0, 2, 70, ssrc)
        address = b"203.0.113.7"
        response[8 : 8 + len(address)] = address
        struct.pack_into(">H", response, 72, 54321)
        assert self.transport is not None
        self.transport.sendto(bytes(response), addr)


@pytest.mark.asyncio
async def test_ip_discovery() -> None:
    loop = asyncio.get_running_loop()
    ports: list[int] = []
    server_transport, _ = await loop.create_datagram_endpoint(
        lambda: _DiscoveryServer(ports), local_addr=("127.0.0.1", 0)
    )
    try:
        socket = await udp.VoiceUDP.create("127.0.0.1", ports[0])
        try:
            address, port = await socket.discover_ip(1234, timeout=2.0)
        finally:
            await socket.close()
    finally:
        # `close()` only completes once pending overlapped operations finish, which
        # the proactor loop cannot do after the test returns; `abort()` frees the
        # socket immediately and keeps ResourceWarnings out of later tests.
        server_transport.abort()

    assert address == "203.0.113.7"
    assert port == 54321


@pytest.mark.asyncio
async def test_ip_discovery_timeout() -> None:
    # A socket pointed at a port that never replies.
    socket = await udp.VoiceUDP.create("127.0.0.1", 9)
    try:
        with pytest.raises(errors.IPDiscoveryError):
            await socket.discover_ip(1, timeout=0.1)
    finally:
        await socket.close()


@pytest.mark.asyncio
async def test_keepalive_round_trip() -> None:
    loop = asyncio.get_running_loop()
    received: asyncio.Queue[bytes] = asyncio.Queue()

    class Echo(asyncio.DatagramProtocol):
        def connection_made(self, transport: asyncio.BaseTransport) -> None:
            self.transport = transport  # type: ignore[attr-defined]

        def datagram_received(self, data: bytes, addr: tuple[str, int]) -> None:
            received.put_nowait(data)
            self.transport.sendto(data, addr)  # type: ignore[attr-defined]

    transport, _ = await loop.create_datagram_endpoint(Echo, local_addr=("127.0.0.1", 0))
    port = transport.get_extra_info("sockname")[1]
    try:
        socket = await udp.VoiceUDP.create("127.0.0.1", port)
        try:
            socket.start_keepalive(interval=0.02)
            data = await asyncio.wait_for(received.get(), 2.0)
            assert len(data) == 8
            await asyncio.sleep(0.1)
            assert socket.latency is not None
        finally:
            await socket.close()
    finally:
        transport.abort()
