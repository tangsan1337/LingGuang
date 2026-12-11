# Copyright (c) 2026-present, XuanQiao contributors
# SPDX-License-Identifier: MIT
"""Play an audio file in a voice channel.

Run with ``python examples/voice_player.py`` after setting ``DISCORD_TOKEN``,
``GUILD_ID``, ``VOICE_CHANNEL_ID`` and ``AUDIO_FILE``.
"""

from __future__ import annotations

import os

import xuanqiao as xq
from xuanqiao.voice.audio import FFmpegSource


async def main() -> None:
    """Connect, play the configured file and disconnect."""
    token = os.environ["DISCORD_TOKEN"]
    guild_id = xq.Snowflake(os.environ["GUILD_ID"])
    channel_id = xq.Snowflake(os.environ["VOICE_CHANNEL_ID"])
    audio_file = os.environ["AUDIO_FILE"]

    bot = xq.GatewayBot(token, intents=xq.Intents.GUILD_VOICE_STATES)
    await bot.start()

    try:
        connection = await bot.voice.connect(guild_id, channel_id)
        await connection.play(FFmpegSource(audio_file))
        await connection.wait_for_audio()
        await connection.disconnect()
    finally:
        await bot.close()


if __name__ == "__main__":
    import asyncio

    asyncio.run(main())
