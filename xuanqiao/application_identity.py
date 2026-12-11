# Copyright (c) 2026-present, XuanQiao contributors
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.
"""Models that describe application identities and game stat profiles.

Application identities link a Discord user to an account in an external
system. The profile stored on an identity powers the game stats widgets that
Discord displays on user profiles.

See the [official documentation](https://discord.com/developers/docs/resources/application-identity-profile)
for more information.
"""

from __future__ import annotations

__all__: typing.Sequence[str] = (
    "ApplicationIdentity",
    "ApplicationIdentityProfile",
    "DynamicField",
    "DynamicFieldType",
    "DynamicMediaField",
    "DynamicNumberField",
    "DynamicStringField",
    "Media",
    "PrimaryProfileData",
    "ProfileData",
)

import typing

import attrs

from xuanqiao.internal import enums

if typing.TYPE_CHECKING:
    from xuanqiao import snowflakes


@typing.final
class DynamicFieldType(int, enums.Enum):
    """The type of a dynamic profile field, which determines its value format."""

    STRING = 1
    """A text value."""

    NUMBER = 2
    """A numeric value."""

    MEDIA = 3
    """A media object containing an image URL."""


@attrs.define(kw_only=True, frozen=True, weakref_slot=False)
class Media:
    """An image that can be displayed in a game stats widget."""

    url: str = attrs.field()
    """The URL of the media asset.

    The URL must be reachable from the public internet, as Discord's media
    unfurler fetches it from Discord's servers rather than the user's client.
    """


@attrs.define(kw_only=True, frozen=True, weakref_slot=False)
class PrimaryProfileData:
    """Pre-configured game stat fields that are generic across many games.

    Every field is optional, so only the stats relevant to your game need to be
    provided.
    """

    season: str | None = attrs.field(default=None)
    """The name of the current season, for example `"Season 3"`."""

    rank_name: str | None = attrs.field(default=None)
    """The name of the current rank, for example `"Silver"`."""

    rank_image: Media | None = attrs.field(default=None)
    """An image representing the current rank."""

    highest_rank: str | None = attrs.field(default=None)
    """The name of the highest rank the user has achieved."""

    highest_rank_image: Media | None = attrs.field(default=None)
    """An image representing the highest rank the user has achieved."""

    featured_played_character: str | None = attrs.field(default=None)
    """The name of the user's featured played character."""

    featured_played_character_image: Media | None = attrs.field(default=None)
    """An image of the user's featured played character."""

    playtime_hours: float | None = attrs.field(default=None)
    """The total playtime in hours.

    This may be a decimal value, for example `69.41`.
    """

    total_wins: int | None = attrs.field(default=None)
    """The total number of wins."""

    current_period_wins: int | None = attrs.field(default=None)
    """The number of wins in the current period, for example the current season."""

    total_games: int | None = attrs.field(default=None)
    """The total number of games played."""

    current_period_games: int | None = attrs.field(default=None)
    """The number of games played in the current period."""

    total_kills: int | None = attrs.field(default=None)
    """The total number of kills."""

    current_period_kills: int | None = attrs.field(default=None)
    """The number of kills in the current period."""

    total_assists: int | None = attrs.field(default=None)
    """The total number of assists."""

    current_period_assists: int | None = attrs.field(default=None)
    """The number of assists in the current period."""

    total_deaths: int | None = attrs.field(default=None)
    """The total number of deaths."""

    current_period_deaths: int | None = attrs.field(default=None)
    """The number of deaths in the current period."""


@attrs.define(kw_only=True, frozen=True, weakref_slot=False)
class DynamicStringField:
    """A custom string field in a game stat profile."""

    name: str = attrs.field()
    """The field name, used as the data key in the widget editor."""

    value: str = attrs.field()
    """The text value of the field."""


@attrs.define(kw_only=True, frozen=True, weakref_slot=False)
class DynamicNumberField:
    """A custom numeric field in a game stat profile."""

    name: str = attrs.field()
    """The field name, used as the data key in the widget editor."""

    value: float = attrs.field()
    """The numeric value of the field."""


@attrs.define(kw_only=True, frozen=True, weakref_slot=False)
class DynamicMediaField:
    """A custom media field in a game stat profile."""

    name: str = attrs.field()
    """The field name, used as the data key in the widget editor."""

    value: Media = attrs.field()
    """The media value of the field."""


DynamicField = DynamicStringField | DynamicNumberField | DynamicMediaField
"""A custom game stat field of any supported type."""


@attrs.define(kw_only=True, frozen=True, weakref_slot=False)
class ProfileData:
    """The game stats stored on an application identity."""

    primary: PrimaryProfileData | None = attrs.field(default=None)
    """The pre-configured game stat fields, if any."""

    dynamic: typing.Sequence[DynamicField] = attrs.field(default=())
    """The custom game stat fields, if any.

    A maximum of 30 dynamic fields may be stored.
    """


@attrs.define(kw_only=True, frozen=True, weakref_slot=False)
class ApplicationIdentityProfile:
    """The profile data stored on an application identity."""

    username: str | None = attrs.field(default=None)
    """The user's username in the external system, if set."""

    metadata: typing.Mapping[str, typing.Any] | None = attrs.field(default=None)
    """Arbitrary application-defined data that is not consumed by Discord."""

    data: ProfileData | None = attrs.field(default=None)
    """The game stats stored on the profile, if any."""


@attrs.define(kw_only=True, frozen=True, weakref_slot=False)
class ApplicationIdentity:
    """An identity that links a Discord user to an external account."""

    user_id: snowflakes.Snowflake = attrs.field()
    """The ID of the Discord user."""

    provider_type: str = attrs.field()
    """The external account provider type."""

    provider_issued_user_id: str = attrs.field()
    """The user's ID in the external system."""

    provider_id: str | None = attrs.field(default=None)
    """A provider-specific identifier used to disambiguate identities.

    This is [`None`][] when the provider did not supply one.
    """
