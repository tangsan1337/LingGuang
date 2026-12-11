from __future__ import annotations

import pytest

from xuanqiao.voice import connection as connection_module


class _FakeGateway:
    can_resume = True
    ssrc = 1234

    def __init__(self, calls: list[str], *, fail: bool = False) -> None:
        self.calls = calls
        self.fail = fail

    async def resume_connection(self, *, timeout: float) -> None:
        self.calls.append("resume")
        if self.fail:
            msg = "resume rejected"
            raise RuntimeError(msg)


class _FakeMedia:
    pass


def _make_connection() -> connection_module.VoiceConnectionImpl:
    connection = connection_module.VoiceConnectionImpl()
    connection._guild_id = 1  # type: ignore[assignment]
    connection._media = _FakeMedia()  # type: ignore[assignment]
    connection._resume_allowed = True
    return connection


@pytest.mark.asyncio
async def test_reconnect_resumes_when_possible() -> None:
    connection = _make_connection()
    calls: list[str] = []
    connection._gateway = _FakeGateway(calls)  # type: ignore[assignment]

    await connection._reconnect()

    assert calls == ["resume"]
    assert connection._connected.is_set()


@pytest.mark.asyncio
async def test_reconnect_falls_back_to_identify(monkeypatch: pytest.MonkeyPatch) -> None:
    connection = _make_connection()
    calls: list[str] = []
    connection._gateway = _FakeGateway(calls, fail=True)  # type: ignore[assignment]

    async def fake_close_transport(self: object) -> None:
        calls.append("close")

    async def fake_connect(self: object) -> None:
        calls.append("connect")

    monkeypatch.setattr(connection_module.VoiceConnectionImpl, "_close_transport", fake_close_transport)
    monkeypatch.setattr(connection_module.VoiceConnectionImpl, "_connect", fake_connect)

    await connection._reconnect()

    assert calls == ["resume", "close", "connect"]
    assert connection._resume_allowed is False


@pytest.mark.asyncio
async def test_reconnect_skips_resume_after_a_new_session(monkeypatch: pytest.MonkeyPatch) -> None:
    connection = _make_connection()
    connection._resume_allowed = False
    calls: list[str] = []
    connection._gateway = _FakeGateway(calls)  # type: ignore[assignment]

    async def fake_close_transport(self: object) -> None:
        calls.append("close")

    async def fake_connect(self: object) -> None:
        calls.append("connect")

    monkeypatch.setattr(connection_module.VoiceConnectionImpl, "_close_transport", fake_close_transport)
    monkeypatch.setattr(connection_module.VoiceConnectionImpl, "_connect", fake_connect)

    await connection._reconnect()

    assert calls == ["close", "connect"]


@pytest.mark.asyncio
async def test_expired_session_falls_back_to_identify(monkeypatch: pytest.MonkeyPatch) -> None:
    from xuanqiao.voice import errors

    connection = _make_connection()
    calls: list[str] = []

    def fake_schedule(self: object) -> None:
        calls.append("reconnect")

    monkeypatch.setattr(connection_module.VoiceConnectionImpl, "_schedule_reconnect", fake_schedule)

    await connection._on_gateway_closed(errors.VoiceGatewayClosedError(4006, "session no longer valid"))

    assert calls == ["reconnect"]
    assert connection._resume_allowed is False
