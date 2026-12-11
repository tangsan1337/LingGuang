# Copyright (c) 2026-present, TangSan
# SPDX-License-Identifier: MIT
"""Create, list and delete a scheduled voice event.

Run with ``python examples/scheduled_events.py`` after setting
``DISCORD_TOKEN``, ``GUILD_ID`` and ``VOICE_CHANNEL_ID``. The bot needs
``MANAGE_EVENTS``, ``VIEW_CHANNEL`` and ``CONNECT`` in the voice channel.
"""

from __future__ import annotations

import asyncio
import datetime
import logging
import os

import xuanqiao as xq

_LOGGER = logging.getLogger("xuanqiao.example.scheduled_events")


async def main() -> None:
    """Create an event an hour from now, list events, then remove the new one."""
    token = os.environ["DISCORD_TOKEN"]
    guild_id = xq.Snowflake(os.environ["GUILD_ID"])
    channel_id = xq.Snowflake(os.environ["VOICE_CHANNEL_ID"])

    rest_app = xq.RESTApp()
    await rest_app.start()

    try:
        async with rest_app.acquire(token, xq.TokenType.BOT) as rest:
            start_time = datetime.datetime.now(datetime.UTC) + datetime.timedelta(hours=1)
            event = await rest.create_voice_event(
                guild_id,
                channel_id,
                "XuanQiao community voice chat",
                start_time,
                description="Created by the scheduled events example.",
            )
            _LOGGER.info("Created event %s at %s", event.id, event.start_time)

            for scheduled in await rest.fetch_scheduled_events(guild_id):
                _LOGGER.info("%s: %s (%s)", scheduled.id, scheduled.name, scheduled.status)

            await rest.delete_scheduled_event(guild_id, event)
            _LOGGER.info("Deleted event %s", event.id)
    finally:
        await rest_app.close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(main())
