from __future__ import annotations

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
