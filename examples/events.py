# Copyright (c) 2026-present, TangSan
# SPDX-License-Identifier: MIT
"""Listen to gateway events without the command framework.

Run with ``python examples/events.py`` after setting ``BOT_TOKEN``. The bot
needs the privileged ``GUILD_MEMBERS`` intent enabled in the Developer Portal
for member events.
"""

from __future__ import annotations

import logging
import os

import xuanqiao as xq

_LOGGER = logging.getLogger("xuanqiao.example.events")

bot = xq.GatewayBot(
    token=os.environ["BOT_TOKEN"],
    intents=(
        xq.Intents.GUILDS
        | xq.Intents.GUILD_MEMBERS
        | xq.Intents.GUILD_MESSAGE_REACTIONS
        | xq.Intents.GUILD_VOICE_STATES
    ),
)


@bot.listen()
async def on_started(_: xq.StartedEvent) -> None:
    """Log the bot identity once the gateway is ready."""
    _LOGGER.info("Connected as %s", bot.get_me())


@bot.listen()
async def on_member_create(event: xq.MemberCreateEvent) -> None:
    """Log members joining a guild."""
    _LOGGER.info("%s joined guild %s", event.member, event.member.guild_id)


@bot.listen()
async def on_member_delete(event: xq.MemberDeleteEvent) -> None:
    """Log members leaving a guild."""
    _LOGGER.info("%s left guild %s", event.user, event.guild_id)


@bot.listen()
async def on_message_delete(event: xq.GuildMessageDeleteEvent) -> None:
    """Log deleted guild messages."""
    _LOGGER.info("Message %s was deleted in %s", event.message_id, event.channel_id)


@bot.listen()
async def on_reaction_add(event: xq.GuildReactionAddEvent) -> None:
    """Log reactions added to guild messages."""
    _LOGGER.info("%s reacted with %s", event.member, event.emoji_name)


@bot.listen()
async def on_voice_state(event: xq.VoiceStateUpdateEvent) -> None:
    """Log users moving between voice channels."""
    old_channel = event.old_state.channel_id if event.old_state is not None else None
    if old_channel != event.state.channel_id:
        _LOGGER.info("User %s moved from %s to %s", event.state.user_id, old_channel, event.state.channel_id)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    bot.run()
