# Copyright (c) 2026-present, TangSan
# SPDX-License-Identifier: MIT

"""DAVE backend backed by the ``davey`` Rust/OpenMLS implementation."""

from __future__ import annotations

__all__: tuple[str, ...] = ("DaveyBackend",)

import typing

from xuanqiao.voice import errors
from xuanqiao.voice.dave import backend as backend_module


class DaveyBackend:
    """A DAVE session implemented through the ``davey`` package."""

    __slots__ = ("_davey", "_session")

    def __init__(self, *, protocol_version: int, user_id: int, channel_id: int, key_pair: object | None = None) -> None:
        try:
            import davey
        except ImportError as exc:  # pragma: no cover - depends on environment
            msg = "the davey package is not installed"
            raise errors.DaveUnavailableError(msg) from exc

        self._davey = davey
        self._session = davey.DaveSession(
            protocol_version, user_id, channel_id, typing.cast("davey.SigningKeyPair | None", key_pair)
        )

    @property
    def protocol_version(self) -> int:
        return int(self._session.protocol_version)

    @property
    def epoch(self) -> int | None:
        return self._session.epoch

    @property
    def ready(self) -> bool:
        return bool(self._session.ready)

    @property
    def can_encrypt(self) -> bool:
        return bool(self._session.can_encrypt)

    @property
    def voice_privacy_code(self) -> str | None:
        return self._session.voice_privacy_code

    def set_ssrc(self, ssrc: int) -> None:  # noqa: ARG002
        # davey selects key domains by user id, so the local SSRC is unused.
        return

    def set_external_sender(self, data: bytes) -> None:
        self._session.set_external_sender(data)

    def get_serialized_key_package(self) -> bytes:
        return bytes(self._session.get_serialized_key_package())

    def process_proposals(
        self,
        operation: backend_module.ProposalsOperation,
        proposals: bytes,
        expected_user_ids: typing.Sequence[int] | None = None,
    ) -> backend_module.CommitWelcome | None:
        davey = self._davey
        op = (
            davey.ProposalsOperationType.append
            if operation is backend_module.ProposalsOperation.APPEND
            else davey.ProposalsOperationType.revoke
        )
        result = self._session.process_proposals(
            op, proposals, list(expected_user_ids) if expected_user_ids is not None else None
        )
        if result is None:
            return None
        return backend_module.CommitWelcome(
            commit=bytes(result.commit), welcome=bytes(result.welcome) if result.welcome is not None else None
        )

    def process_commit(self, commit: bytes) -> bool:
        return bool(self._session.process_commit(commit))

    def process_welcome(self, welcome: bytes, recognized_user_ids: typing.Sequence[int] | None = None) -> None:
        self._session.process_welcome(welcome, list(recognized_user_ids) if recognized_user_ids is not None else None)

    def prepare_transition(self, transition_id: int, protocol_version: int) -> None:
        self._session.prepare_transition(transition_id, protocol_version)

    def execute_transition(self, transition_id: int) -> bool:
        return bool(self._session.execute_transition(transition_id))

    def encrypt_opus(self, frame: bytes) -> bytes:
        try:
            return bytes(self._session.encrypt_opus(frame))
        except ValueError as exc:
            msg = f"DAVE encryption failed: {exc}"
            raise errors.DaveError(msg) from exc

    def decrypt(self, user_id: int, frame: bytes) -> bytes:
        davey = self._davey
        try:
            return bytes(self._session.decrypt(user_id, davey.MediaType.audio, frame))
        except ValueError as exc:
            msg = f"DAVE decryption failed for user {user_id}: {exc}"
            raise errors.DaveError(msg) from exc

    def can_passthrough(self, user_id: int) -> bool:
        return bool(self._session.can_passthrough(user_id))

    def set_passthrough_mode(self, enabled: bool, expiry_seconds: int | None = None) -> None:
        self._session.set_passthrough_mode(enabled, expiry_seconds)

    def reset(self) -> None:
        self._session.reset()

    def close(self) -> None:
        # davey has no explicit close; dropping the session releases the group.
        return
