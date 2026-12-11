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
from __future__ import annotations

import pytest

from xuanqiao import soundboard
from xuanqiao import urls
from xuanqiao.internal import routes


class TestSoundboardSound:
    @pytest.fixture
    def model(self):
        return soundboard.SoundboardSound(
            sound_id=123,
            name="quack",
            volume=1.0,
            emoji_id=None,
            emoji_name="🦆",
            guild_id=None,
            available=True,
            user=None,
        )

    def test_id_is_the_sound_id(self, model):
        assert model.id == 123
        assert int(model) == 123

    def test_make_url_defaults_to_mp3(self, model):
        assert str(model.make_url()) == f"{urls.CDN_URL}/soundboard-sounds/123.mp3"

    def test_make_url_ogg(self, model):
        assert str(model.make_url(file_format="OGG")) == f"{urls.CDN_URL}/soundboard-sounds/123.ogg"

    def test_make_url_rejects_invalid_format(self, model):
        with pytest.raises(TypeError):
            model.make_url(file_format="WAV")  # type: ignore[arg-type]

    def test_cdn_route_is_defined(self):
        assert isinstance(routes.CDN_SOUNDBOARD_SOUND, routes.CDNRoute)
