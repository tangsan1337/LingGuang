# Copyright (c) 2026-present, TangSan
# SPDX-License-Identifier: MIT
"""Create a webhook, post through it, edit the message and clean up.

Run with ``python examples/webhooks.py`` after setting ``DISCORD_TOKEN`` and
``CHANNEL_ID``. The bot needs ``MANAGE_WEBHOOKS`` in the target channel.
"""

from __future__ import annotations

import asyncio
import logging
import os

import xuanqiao as xq

_LOGGER = logging.getLogger("xuanqiao.example.webhooks")


async def main() -> None:
    """Exercise the webhook lifecycle."""
    token = os.environ["DISCORD_TOKEN"]
    channel_id = xq.Snowflake(os.environ["CHANNEL_ID"])

    rest_app = xq.RESTApp()
    await rest_app.start()

    try:
        async with rest_app.acquire(token, xq.TokenType.BOT) as rest:
            webhook = await rest.create_webhook(channel_id, "XuanQiao example")
            _LOGGER.info("Created webhook %s", webhook.id)

            try:
                message = await webhook.execute("Hello from a XuanQiao webhook!")
                _LOGGER.info("Posted message %s", message.id)

                edited = await webhook.edit_message(message, content="Edited by XuanQiao.")
                _LOGGER.info("Edited message %s", edited.id)
            finally:
                await webhook.delete()
                _LOGGER.info("Deleted webhook %s", webhook.id)
    finally:
        await rest_app.close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(main())
