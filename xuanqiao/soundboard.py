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
"""Models that describe Discord soundboard sounds."""

from __future__ import annotations

__all__: typing.Sequence[str] = ("SoundboardSound",)

import typing

import attrs

from xuanqiao import snowflakes
from xuanqiao import urls
from xuanqiao.internal import attrs_extensions
from xuanqiao.internal import routes

if typing.TYPE_CHECKING:
    from xuanqiao import files
    from xuanqiao import users


@attrs_extensions.with_copy
@attrs.define(kw_only=True, weakref_slot=False)
class SoundboardSound(snowflakes.Unique):
    """Represents a soundboard sound.

    Soundboard sounds are either guild sounds or the default sounds that are
    available to every user.
    """

    sound_id: snowflakes.Snowflake = attrs.field(hash=True, repr=True)
    """The ID of this sound."""

    @property
    def id(self) -> snowflakes.Snowflake:
        """The ID of this sound.

        Soundboard sounds use `sound_id` on the API, but this alias allows them
        to be passed wherever a unique entity is accepted.
        """
        return self.sound_id

    name: str = attrs.field(eq=False, hash=False, repr=True)
    """The name of this sound."""

    volume: float = attrs.field(eq=False, hash=False, repr=True)
    """The volume of this sound, from `0` to `1`."""

    emoji_id: snowflakes.Snowflake | None = attrs.field(eq=False, hash=False, repr=True)
    """The ID of this sound's custom emoji, if it uses a custom emoji."""

    emoji_name: str | None = attrs.field(eq=False, hash=False, repr=True)
    """The unicode character of this sound's standard emoji, if it uses one."""

    guild_id: snowflakes.Snowflake | None = attrs.field(eq=False, hash=False, repr=True)
    """The ID of the guild this sound belongs to.

    This is [`None`][] for the default soundboard sounds that are available to
    every user.
    """

    available: bool = attrs.field(eq=False, hash=False, repr=True)
    """Whether this sound can currently be used.

    This may be [`False`][] due to a loss of server boosts.
    """

    user: users.User | None = attrs.field(eq=False, hash=False, repr=False)
    """The user that created this sound, if known.

    This is only included if the bot has the
    [`xuanqiao.permissions.Permissions.CREATE_GUILD_EXPRESSIONS`][] or
    [`xuanqiao.permissions.Permissions.MANAGE_GUILD_EXPRESSIONS`][] permission.
    """

    def make_url(self, *, file_format: typing.Literal["MP3", "OGG"] = "MP3") -> files.URL:
        """Generate the CDN URL for this sound.

        Parameters
        ----------
        file_format
            The format to download this sound in. Supports `MP3` and `OGG`.

        Returns
        -------
        xuanqiao.files.URL
            The URL of the sound file.

        Raises
        ------
        TypeError
            If an invalid format is passed for `file_format`.
        """
        return routes.CDN_SOUNDBOARD_SOUND.compile_to_file(
            urls.CDN_URL, sound_id=self.sound_id, file_format=file_format
        )
