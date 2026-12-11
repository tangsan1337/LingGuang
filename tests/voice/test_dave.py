from __future__ import annotations

import pytest

from xuanqiao.voice import errors
from xuanqiao.voice import media
from xuanqiao.voice.dave import DaveConfig
from xuanqiao.voice.dave import create_backend
from xuanqiao.voice.dave import davey_available
from xuanqiao.voice.dave import libdave_available


@pytest.mark.skipif(not davey_available(), reason="davey is not installed")
def test_davey_backend_basics() -> None:
    backend = create_backend(DaveConfig(backend="davey"), user_id=123, channel_id=456)
    try:
        assert backend.protocol_version == 1
        key_package = backend.get_serialized_key_package()
        assert len(key_package) > 32
        # Before an MLS group exists there is no sender key to encrypt with.
        assert backend.can_encrypt is False
        assert backend.voice_privacy_code is None
    finally:
        backend.close()


@pytest.mark.skipif(not libdave_available(), reason="libdave is not available")
def test_libdave_backend_basics() -> None:
    backend = create_backend(DaveConfig(backend="libdave"), user_id=123, channel_id=456)
    try:
        assert backend.protocol_version == 1
        key_package = backend.get_serialized_key_package()
        assert len(key_package) > 32
        assert backend.encrypt_opus(b"frame") == b"frame"
    finally:
        backend.close()


def test_missing_backends_raise_instead_of_downgrading(monkeypatch: pytest.MonkeyPatch) -> None:
    from xuanqiao.voice.dave import backend as backend_module
    from xuanqiao.voice.dave import libdave_backend

    monkeypatch.setattr(backend_module, "davey_available", lambda: False)
    monkeypatch.setattr(libdave_backend.LibdaveBackend, "is_available", staticmethod(lambda *_args, **_kwargs: False))

    with pytest.raises(errors.DaveUnavailableError):
        create_backend(DaveConfig(backend="auto"), user_id=1, channel_id=2)


def test_media_drops_frames_when_dave_is_required_but_missing() -> None:
    plane = media.VoiceMedia(ssrc=1)
    plane.bind_dave(None, protocol_version=1, downgraded=False)
    assert plane._protect_frame(b"frame") is None


def test_media_passes_silence_and_transport_only_frames() -> None:
    plane = media.VoiceMedia(ssrc=1)
    plane.bind_dave(None, protocol_version=1, downgraded=True)
    assert plane._protect_frame(b"frame") == b"frame"

    plane.bind_dave(None, protocol_version=1, downgraded=False)
    assert plane._protect_frame(media._SILENCE_FRAME) == media._SILENCE_FRAME
