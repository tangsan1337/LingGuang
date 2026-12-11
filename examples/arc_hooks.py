# Copyright (c) 2026-present, TangSan
# SPDX-License-Identifier: MIT
"""Checks, cooldowns, dependency injection and error handlers.

Run with ``python examples/arc_hooks.py`` after setting ``BOT_TOKEN``.
"""

from __future__ import annotations

import logging
import os

import xuanqiao as xq
from xuanqiao import arc

_LOGGER = logging.getLogger("xuanqiao.example.hooks")

bot = xq.GatewayBot(token=os.environ["BOT_TOKEN"], intents=xq.Intents.GUILDS)
client = arc.GatewayClient(bot)


class Counter:
    """A tiny in-memory dependency shared by commands."""

    def __init__(self) -> None:
        self.value = 0


counter = Counter()
client.set_type_dependency(Counter, counter)


def log_command(ctx: arc.Context[arc.GatewayClient]) -> None:
    """Log every command invocation before it runs."""
    _LOGGER.info("Running /%s for %s", ctx.command.name, ctx.author)


def no_bots(ctx: arc.Context[arc.GatewayClient]) -> arc.HookResult:
    """Abort silently when a bot account invokes the command."""
    if ctx.author.is_bot:
        return arc.HookResult(abort=True)
    return arc.HookResult()


@client.include
@arc.with_hook(arc.guild_only)
@arc.with_hook(arc.global_limiter(10.0, 3))
@arc.with_hook(log_command)
@arc.with_hook(no_bots)
@arc.slash_command("count", "Increment a counter (3 uses per 10 seconds).")
async def count(ctx: arc.GatewayContext, state: Counter = arc.inject()) -> None:  # noqa: B008
    """Increment an injected counter."""
    state.value += 1
    await ctx.respond(f"Counter: **{state.value}**")


@count.set_error_handler
async def count_error_handler(ctx: arc.GatewayContext, exc: Exception) -> None:
    """Turn the cooldown error into a friendly message."""
    if isinstance(exc, arc.UnderCooldownError):
        await ctx.respond(f"Slow down! Try again in `{exc.retry_after:.1f}` seconds.", flags=xq.MessageFlag.EPHEMERAL)
        return
    raise exc


bot.run()
