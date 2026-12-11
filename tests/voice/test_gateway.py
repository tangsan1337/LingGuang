from __future__ import annotations

import pytest

from xuanqiao.voice.gateway import VoiceGateway
from xuanqiao.voice.gateway import VoiceOp


def test_gateway_url_is_normalised() -> None:
    gateway = VoiceGateway(
        guild_id=1,
        channel_id=2,
        user_id=3,
        session_id="session",
        token="token",
        endpoint="wss://example.discord.media:443/",
    )
    assert gateway._build_url() == "wss://example.discord.media:443/?v=8"


def test_gateway_url_without_scheme() -> None:
    gateway = VoiceGateway(
        guild_id=1, channel_id=2, user_id=3, session_id="session", token="token", endpoint="example.discord.media"
    )
    assert gateway._build_url() == "wss://example.discord.media/?v=8"


def test_required_voice_opcodes() -> None:
    assert VoiceOp.IDENTIFY == 0
    assert VoiceOp.SELECT_PROTOCOL == 1
    assert VoiceOp.HEARTBEAT == 3
    assert VoiceOp.SESSION_DESCRIPTION == 4
    assert VoiceOp.DAVE_MLS_EXTERNAL_SENDER == 25
    assert VoiceOp.DAVE_MLS_INVALID_COMMIT_WELCOME == 31


def test_create_dave_registers_local_ssrc(monkeypatch: pytest.MonkeyPatch) -> None:
    from xuanqiao.voice import gateway as gateway_module

    recorded: list[int] = []

    class FakeBackend:
        def set_ssrc(self, ssrc: int) -> None:
            recorded.append(ssrc)

    monkeypatch.setattr(gateway_module, "create_backend", lambda *_args, **_kwargs: FakeBackend())

    gateway = VoiceGateway(guild_id=1, channel_id=2, user_id=3, session_id="session", token="token", endpoint="e")
    gateway._ready = gateway_module.VoiceReady(
        ssrc=1234, ip="127.0.0.1", port=50000, modes=("aead_aes256_gcm_rtpsize",), experiments=()
    )

    gateway._create_dave(1)

    assert recorded == [1234]


def _ready() -> object:
    from xuanqiao.voice import gateway as gateway_module

    return gateway_module.VoiceReady(
        ssrc=1234, ip="127.0.0.1", port=50000, modes=("aead_aes256_gcm_rtpsize",), experiments=()
    )


def test_can_resume_requires_a_session() -> None:
    gateway = VoiceGateway(guild_id=1, channel_id=2, user_id=3, session_id="", token="", endpoint="e")
    assert gateway.can_resume is False

    gateway._session_id = "session"
    gateway._token = "token"
    assert gateway.can_resume is False  # no Ready yet

    gateway._ready = _ready()  # type: ignore[assignment]
    assert gateway.can_resume is True


@pytest.mark.asyncio
async def test_resume_connection_sends_opcode_7(monkeypatch: pytest.MonkeyPatch) -> None:
    from xuanqiao.voice import gateway as gateway_module

    sent: list[dict[str, object]] = []
    closed: list[bool] = []

    gateway = VoiceGateway(guild_id=1, channel_id=2, user_id=3, session_id="session", token="token", endpoint="e")
    gateway._ready = _ready()  # type: ignore[assignment]
    gateway._seq = 42

    async def fake_close_socket(self: object, code: int = 1000, reason: str = "") -> None:
        closed.append(True)

    async def fake_open_socket(self: object, timeout: float) -> None:
        return

    async def fake_send_json(self: object, payload: object) -> None:
        data = dict(payload)  # type: ignore[arg-type]
        sent.append(data)
        if int(data["op"]) == int(gateway_module.VoiceOp.RESUME):
            gateway._resumed_event.set()

    monkeypatch.setattr(gateway_module.VoiceGateway, "_close_socket", fake_close_socket)
    monkeypatch.setattr(gateway_module.VoiceGateway, "_open_socket", fake_open_socket)
    monkeypatch.setattr(gateway_module.VoiceGateway, "send_json", fake_send_json)

    ready = await gateway.resume_connection(timeout=1.0)

    assert ready is gateway._ready
    assert closed == [True]
    assert sent == [
        {
            "op": int(gateway_module.VoiceOp.RESUME),
            "d": {"server_id": "1", "session_id": "session", "token": "token", "seq_ack": 42},
        }
    ]


@pytest.mark.asyncio
async def test_resume_connection_requires_ready() -> None:
    from xuanqiao.voice import errors

    gateway = VoiceGateway(guild_id=1, channel_id=2, user_id=3, session_id="session", token="token", endpoint="e")

    with pytest.raises(errors.VoiceStateError):
        await gateway.resume_connection()


@pytest.mark.asyncio
async def test_hello_records_matching_gateway_version(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.setattr(VoiceGateway, "_start_heartbeat", lambda _self: None)
    gateway = VoiceGateway(guild_id=1, channel_id=2, user_id=3, session_id="session", token="token", endpoint="e")

    with caplog.at_level("WARNING", logger="xuanqiao.voice.gateway"):
        await gateway._handle_json(VoiceOp.HELLO, {"heartbeat_interval": 41_250, "v": 8})

    assert gateway.gateway_version == 8
    assert gateway._heartbeat_interval == pytest.approx(41.25)
    assert caplog.records == []


@pytest.mark.asyncio
async def test_hello_warns_when_gateway_version_is_lower(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.setattr(VoiceGateway, "_start_heartbeat", lambda _self: None)
    gateway = VoiceGateway(guild_id=1, channel_id=2, user_id=3, session_id="session", token="token", endpoint="e")

    with caplog.at_level("WARNING", logger="xuanqiao.voice.gateway"):
        await gateway._handle_json(VoiceOp.HELLO, {"heartbeat_interval": 41_250, "v": 7})

    assert gateway.gateway_version == 7
    assert len(caplog.records) == 1
    assert caplog.records[0].levelname == "WARNING"
    assert "negotiated v7" in caplog.records[0].getMessage()


@pytest.mark.asyncio
async def test_hello_without_version_is_not_fatal(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(VoiceGateway, "_start_heartbeat", lambda _self: None)
    gateway = VoiceGateway(guild_id=1, channel_id=2, user_id=3, session_id="session", token="token", endpoint="e")

    await gateway._handle_json(VoiceOp.HELLO, {"heartbeat_interval": 41_250})

    assert gateway.gateway_version == 0


@pytest.mark.asyncio
async def test_dave_downgrade_is_logged(caplog: pytest.LogCaptureFixture) -> None:
    gateway = VoiceGateway(guild_id=1, channel_id=2, user_id=3, session_id="session", token="token", endpoint="e")

    with caplog.at_level("WARNING", logger="xuanqiao.voice.gateway"):
        await gateway._init_dave(0)

    assert gateway.dave_downgraded is True
    assert any("DAVE v0" in record.getMessage() for record in caplog.records)


@pytest.mark.asyncio
async def test_dave_downgrade_is_quiet_when_disabled(caplog: pytest.LogCaptureFixture) -> None:
    gateway = VoiceGateway(
        guild_id=1, channel_id=2, user_id=3, session_id="session", token="token", endpoint="e", enable_dave=False
    )

    with caplog.at_level("WARNING", logger="xuanqiao.voice.gateway"):
        await gateway._init_dave(0)

    assert gateway.dave_downgraded is True
    assert caplog.records == []
