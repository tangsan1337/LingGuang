# Copyright (c) 2026-present, TangSan
# SPDX-License-Identifier: MIT
"""Create polls and react to votes.

Run with ``python examples/polls.py`` after setting ``BOT_TOKEN``. Use
``/poll`` to post a poll; votes are logged to stdout.
"""

from __future__ import annotations

import logging
import os

import xuanqiao as xq
from xuanqiao import arc

_LOGGER = logging.getLogger("xuanqiao.example.polls")

bot = xq.GatewayBot(token=os.environ["BOT_TOKEN"], intents=xq.Intents.GUILDS)
client = arc.GatewayClient(bot)


@client.include
@arc.slash_command("poll", "Create a quick poll.")
async def poll(ctx: arc.GatewayContext, question: arc.Option[str, arc.StrParams("Question", max_length=300)]) -> None:
    """Post a three-answer poll that runs for 24 hours."""
    poll_builder = xq.impl.PollBuilder(question_text=question, allow_multiselect=False, duration=24)
    poll_builder.add_answer(text="Yes")
    poll_builder.add_answer(text="No")
    poll_builder.add_answer(text="Maybe")
    await ctx.respond("Vote below!", poll=poll_builder)


@bot.listen()
async def on_poll_vote(event: xq.PollVoteCreateEvent) -> None:
    """Log each vote."""
    _LOGGER.info("User %s voted for answer %s on message %s", event.user_id, event.answer_id, event.message_id)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    bot.run()
