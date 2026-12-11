# Copyright (c) 2026-present, TangSan
# SPDX-License-Identifier: MIT
"""Connect to a voice channel and print incoming audio levels.

Run with ``python examples/voice_receiver.py`` after setting ``DISCORD_TOKEN``,
``GUILD_ID`` and ``VOICE_CHANNEL_ID``. Join the channel with a second client
and speak while the example is running. Decoding incoming audio requires
libopus (``XUANQIAO_OPUS_PATH`` or a system library).
"""

from __future__ import annotations

import array
import asyncio
import logging
import os

import xuanqiao as xq
from xuanqiao.voice.audio import AudioSink

_LOGGER = logging.getLogger("xuanqiao.example.voice_receiver")


class LevelSink(AudioSink):
    """Count frames and track the peak sample per speaker."""

    def __init__(self) -> None:
        self.frames: dict[int, int] = {}
        self.peak: dict[int, int] = {}

    def write(self, user_id: int, pcm: bytes) -> None:
        """Consume one decoded 20 ms frame."""
        samples = array.array("h")
        samples.frombytes(pcm)
        peak = max((abs(sample) for sample in samples), default=0)
        self.frames[user_id] = self.frames.get(user_id, 0) + 1
        self.peak[user_id] = max(self.peak.get(user_id, 0), peak)


async def main() -> None:
    """Join, listen for a few seconds, then report and disconnect."""
    token = os.environ["DISCORD_TOKEN"]
    guild_id = xq.Snowflake(os.environ["GUILD_ID"])
    channel_id = xq.Snowflake(os.environ["VOICE_CHANNEL_ID"])
    seconds = float(os.environ.get("LISTEN_SECONDS", "8"))

    bot = xq.GatewayBot(token, intents=xq.Intents.GUILD_VOICE_STATES)
    await bot.start()

    try:
        connection = await bot.voice.connect(guild_id, channel_id)
        sink = LevelSink()
        connection.add_audio_sink(sink)

        _LOGGER.info(
            "Listening in %s for %.1fs (mode=%s, DAVE v%s)",
            channel_id,
            seconds,
            connection.mode,
            connection.dave_protocol_version,
        )
        try:
            await asyncio.sleep(seconds)
        finally:
            connection.remove_audio_sink(sink)
            await connection.disconnect()

        if not sink.frames:
            _LOGGER.info("No decoded audio arrived.")
        for user_id, frames in sink.frames.items():
            _LOGGER.info("User %s: %s frames, peak %s/32767", user_id, frames, sink.peak[user_id])
    finally:
        await bot.close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(main())
