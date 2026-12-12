from __future__ import annotations

import typing as t

import pytest

import xuanqiao
from xuanqiao import arc

from mock_client import MockClient


class FakeRest:
    def __init__(self) -> None:
        self.calls: list[tuple[xuanqiao.SnowflakeishOr[xuanqiao.PartialGuild] | None, list[t.Any]]] = []

    async def fetch_application_commands(
        self,
        application: t.Any,
        guild: xuanqiao.SnowflakeishOr[xuanqiao.PartialGuild] | None = None,
    ) -> t.Sequence[t.Any]:
        return []

    async def set_application_commands(
        self,
        application: t.Any,
        builders: t.Sequence[t.Any],
        guild: xuanqiao.SnowflakeishOr[xuanqiao.PartialGuild] | None = None,
    ) -> t.Sequence[t.Any]:
        self.calls.append((guild, list(builders)))
        return []


class FakeApp:
    def __init__(self) -> None:
        self.rest = FakeRest()


@pytest.mark.asyncio
async def test_resync_commands_force_guild_skips_globals() -> None:
    app = FakeApp()
    client = MockClient(app)
    client._application = t.cast("xuanqiao.Application", object())

    plugin = arc.GatewayPlugin("test_plugin")

    @plugin.include
    @arc.slash_command("ping", "Ping the bot")
    async def ping(ctx: arc.GatewayContext) -> None:
        await ctx.respond("pong")

    client.add_plugin(plugin)

    await client.resync_commands(guild=123456789012345678)

    assert len(app.rest.calls) == 1
    guild, builders = app.rest.calls[0]
    assert guild == xuanqiao.Snowflake(123456789012345678)
    assert [builder.name for builder in builders] == ["ping"]
