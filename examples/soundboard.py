# Copyright (c) 2026-present, XuanQiao contributors
# SPDX-License-Identifier: MIT
"""List and play a soundboard sound.

Run with ``python examples/soundboard.py`` after setting ``DISCORD_TOKEN``,
``GUILD_ID`` and ``VOICE_CHANNEL_ID``.
"""

from __future__ import annotations

import logging
import os

import xuanqiao as xq

_LOGGER = logging.getLogger("xuanqiao.example.soundboard")


async def main() -> None:
    """Print the default sounds, then play one in the configured channel."""
    token = os.environ["DISCORD_TOKEN"]
    guild_id = xq.Snowflake(os.environ["GUILD_ID"])
    channel_id = xq.Snowflake(os.environ["VOICE_CHANNEL_ID"])

    bot = xq.GatewayBot(token, intents=xq.Intents.GUILD_VOICE_STATES)

    try:
        await bot.start()

        default_sounds = await bot.rest.fetch_default_soundboard_sounds()
        for sound in default_sounds:
            _LOGGER.info("%s: %s (%s)", sound.sound_id, sound.name, sound.make_url())

        connection = await bot.voice.connect(guild_id, channel_id)
        try:
            guild_sounds = await bot.rest.fetch_guild_soundboard_sounds(guild_id)
            if guild_sounds:
                await bot.rest.send_soundboard_sound(channel_id, guild_sounds[0])
        finally:
            await connection.disconnect()
    finally:
        await bot.close()


if __name__ == "__main__":
    import asyncio

    asyncio.run(main())
