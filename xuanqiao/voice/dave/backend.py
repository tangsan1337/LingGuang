# Copyright (c) 2026-present, TangSan
# SPDX-License-Identifier: MIT

"""DAVE end-to-end encryption backends.

XuanQiao supports two interchangeable DAVE implementations:

- ``libdave`` (Discord's official C++ implementation, loaded through ``ctypes``)
- ``davey`` (a Rust/OpenMLS implementation with prebuilt Python wheels)

The rest of the voice subsystem talks to the small :class:`DaveBackend`
protocol, so neither backend leaks into the gateway or audio code.

DAVE is mandatory for non-stage voice channels since March 2026. If no backend
is available the voice connection fails with
:class:`xuanqiao.voice.errors.DaveUnavailableError` instead of silently
falling back to transport-only encryption.
"""

from __future__ import annotations

__all__: tuple[str, ...] = (
    "DAVE_PROTOCOL_VERSION",
    "CommitWelcome",
    "DaveBackend",
    "DaveConfig",
    "ProposalsOperation",
    "create_backend",
    "davey_available",
    "libdave_available",
)

import dataclasses
import enum
import importlib.util
import typing

from xuanqiao.voice import errors

if typing.TYPE_CHECKING:
    import os


class ProposalsOperation(enum.IntEnum):
    """MLS proposal operation type carried by voice opcode 27."""

    APPEND = 0
    REVOKE = 1


@dataclasses.dataclass(frozen=True, slots=True)
class CommitWelcome:
    """The result of processing MLS proposals."""

    commit: bytes | None
    welcome: bytes | None


#: Highest DAVE protocol version implemented by XuanQiao.
#:
#: Discord currently negotiates protocol version 1. The gateway may ask for an
#: older version; both backends support v1 and v0 (transport only).
DAVE_PROTOCOL_VERSION: int = 1


class DaveBackend(typing.Protocol):
    """Protocol implemented by every DAVE backend."""

    @property
    def protocol_version(self) -> int: ...

    @property
    def epoch(self) -> int | None: ...

    @property
    def ready(self) -> bool: ...

    @property
    def can_encrypt(self) -> bool: ...

    @property
    def voice_privacy_code(self) -> str | None: ...

    def set_ssrc(self, ssrc: int) -> None: ...
    def set_external_sender(self, data: bytes) -> None: ...
    def get_serialized_key_package(self) -> bytes: ...
    def process_proposals(
        self, operation: ProposalsOperation, proposals: bytes, expected_user_ids: typing.Sequence[int] | None = None
    ) -> CommitWelcome | None: ...
    def process_commit(self, commit: bytes) -> bool: ...
    def process_welcome(self, welcome: bytes, recognized_user_ids: typing.Sequence[int] | None = None) -> None: ...
    def prepare_transition(self, transition_id: int, protocol_version: int) -> None: ...
    def execute_transition(self, transition_id: int) -> bool: ...
    def encrypt_opus(self, frame: bytes) -> bytes: ...
    def decrypt(self, user_id: int, frame: bytes) -> bytes: ...
    def can_passthrough(self, user_id: int) -> bool: ...
    def set_passthrough_mode(self, enabled: bool, expiry_seconds: int | None = None) -> None: ...
    def reset(self) -> None: ...
    def close(self) -> None: ...


@dataclasses.dataclass(frozen=True, slots=True)
class DaveConfig:
    """Configuration for a DAVE session.

    Parameters
    ----------
    backend:
        ``"auto"`` (prefer libdave when explicitly configured, otherwise
        davey), ``"libdave"`` or ``"davey"``.
    library_path:
        Path to the libdave shared library. When omitted, the ``LIBDAVE_PATH``
        environment variable and the system library search path are used.
    protocol_version:
        Highest protocol version to offer. Defaults to the current Discord
        protocol version.
    """

    backend: typing.Literal["auto", "libdave", "davey"] = "auto"
    library_path: str | os.PathLike[str] | None = None
    protocol_version: int = DAVE_PROTOCOL_VERSION


def davey_available() -> bool:
    """Whether the ``davey`` package can be imported."""
    return importlib.util.find_spec("davey") is not None


def libdave_available(config: DaveConfig | None = None) -> bool:
    """Whether the official libdave shared library can be located and loaded."""
    from xuanqiao.voice.dave import libdave_backend

    return libdave_backend.LibdaveBackend.is_available(config.library_path if config else None)


def create_backend(config: DaveConfig, *, user_id: int, channel_id: int, key_pair: object | None = None) -> DaveBackend:
    """Create a DAVE backend for a voice session.

    Raises
    ------
    DaveUnavailableError
        If no usable DAVE implementation is installed.
    """
    if config.protocol_version < 1:
        msg = "DAVE protocol version must be at least 1"
        raise errors.DaveError(msg)

    if config.backend in {"auto", "libdave"}:
        from xuanqiao.voice.dave import libdave_backend

        if libdave_backend.LibdaveBackend.is_available(config.library_path):
            try:
                return libdave_backend.LibdaveBackend(
                    protocol_version=config.protocol_version,
                    user_id=user_id,
                    channel_id=channel_id,
                    library_path=config.library_path,
                )
            except Exception as exc:
                if config.backend == "libdave":
                    msg = f"failed to initialise the libdave backend: {exc}"
                    raise errors.DaveError(msg) from exc
                # auto mode: fall through to davey

    if config.backend in {"auto", "davey"} and davey_available():
        from xuanqiao.voice.dave import davey_backend

        return davey_backend.DaveyBackend(
            protocol_version=config.protocol_version, user_id=user_id, channel_id=channel_id, key_pair=key_pair
        )

    msg = (
        "DAVE end-to-end encryption is required for this voice channel, but no "
        "DAVE backend is available. Install `davey` (or provide the official "
        "libdave shared library and set LIBDAVE_PATH) before connecting. "
        "XuanQiao will not silently downgrade to unencrypted voice."
    )
    raise errors.DaveUnavailableError(msg)
