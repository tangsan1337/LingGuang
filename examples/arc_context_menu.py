# Copyright (c) 2026-present, TangSan
# SPDX-License-Identifier: MIT
"""User and message context menu commands.

Context menu commands appear in the right-click menu. Run with
``python examples/arc_context_menu.py`` after setting ``BOT_TOKEN``.
"""

from __future__ import annotations

import os

import xuanqiao as xq
from xuanqiao import arc

bot = xq.GatewayBot(token=os.environ["BOT_TOKEN"], intents=xq.Intents.GUILDS)
client = arc.GatewayClient(bot)


@client.include
@arc.user_command("Show avatar")
async def show_avatar(ctx: arc.GatewayContext, user: xq.User) -> None:
    """Send the clicked user's avatar as an ephemeral message."""
    await ctx.respond(attachment=user.display_avatar_url, flags=xq.MessageFlag.EPHEMERAL)


@client.include
@arc.message_command("Quote message")
async def quote_message(ctx: arc.GatewayContext, message: xq.Message) -> None:
    """Quote the clicked message."""
    content = message.content or "(no text content)"
    await ctx.respond(f"> {content}\n— {message.author.mention}")


bot.run()
