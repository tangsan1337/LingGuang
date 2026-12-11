# XuanQiao Examples - A collection of examples for XuanQiao.
#
# To the extent possible under law, the author(s) have dedicated all copyright
# and related and neighboring rights to this software to the public domain worldwide.
# This software is distributed without any warranty.
#
# You should have received a copy of the CC0 Public Domain Dedication along with this software.
# If not, see <https://creativecommons.org/publicdomain/zero/1.0/>.
"""Publish game stats for a user's application identity.

The target user must have authorized the application with the
``application_identities.write`` OAuth2 scope, and the bot must belong to the
same application.

Run with ``python examples/game_stats.py`` after setting ``DISCORD_TOKEN``,
``APPLICATION_ID``, ``USER_ID`` and ``PROVIDER_ISSUED_USER_ID``.
"""

from __future__ import annotations

import asyncio
import logging
import os

import xuanqiao

_LOGGER = logging.getLogger("xuanqiao.example.game_stats")


async def main() -> None:
    """Store a game stats profile, then list the user's identities."""
    token = os.environ["DISCORD_TOKEN"]
    application_id = xuanqiao.Snowflake(os.environ["APPLICATION_ID"])
    user_id = xuanqiao.Snowflake(os.environ["USER_ID"])
    provider_issued_user_id = os.environ["PROVIDER_ISSUED_USER_ID"]

    rest_app = xuanqiao.RESTApp()
    await rest_app.start()

    try:
        async with rest_app.acquire(token, xuanqiao.TokenType.BOT) as rest:
            profile = await rest.update_application_identity_profile(
                application_id,
                user_id,
                provider_issued_user_id,
                username="XuanQiao player",
                data=xuanqiao.ProfileData(
                    primary=xuanqiao.PrimaryProfileData(
                        season="Season 3", rank_name="Silver", playtime_hours=12.5, total_wins=7
                    ),
                    dynamic=[
                        xuanqiao.DynamicNumberField(name="currency", value=1234),
                        xuanqiao.DynamicStringField(name="title", value="Explorer"),
                    ],
                ),
            )
            _LOGGER.info("Stored profile: %s", profile)

            identities = await rest.fetch_user_application_identities(application_id, user_id)
            for identity in identities:
                _LOGGER.info("Identity %s/%s", identity.provider_type, identity.provider_issued_user_id)

            fetched = await rest.fetch_application_identity_profile(application_id, user_id, provider_issued_user_id)
            _LOGGER.info("Fetched profile: %s", fetched)
    finally:
        await rest_app.close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(main())
