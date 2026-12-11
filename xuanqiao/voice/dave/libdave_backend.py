# Copyright (c) 2026-present, TangSan
# SPDX-License-Identifier: MIT

"""DAVE backend built on Discord's official ``libdave`` C API (via ctypes).

The shared library is loaded lazily. Set ``LIBDAVE_PATH`` (or pass
``DaveConfig(library_path=...)``) to point XuanQiao at a libdave build. Release
artifacts are published by Discord at
https://github.com/discord/libdave/releases.

This backend is a thin, explicit translation layer: every cryptographic
operation is performed by libdave. XuanQiao does not implement MLS itself.
"""

from __future__ import annotations

__all__: tuple[str, ...] = ("LibdaveBackend",)

import ctypes
import ctypes.util
import logging
import os
import pathlib
import sys
import threading
import time
import typing

from xuanqiao.voice import errors
from xuanqiao.voice.dave import backend as backend_module

_LOGGER: typing.Final[logging.Logger] = logging.getLogger("xuanqiao.voice.dave.libdave")

_DAVE_CODEC_OPUS = 1
_DAVE_MEDIA_TYPE_AUDIO = 0
_DAVE_CODEC_VP8 = 2

_ENCRYPTOR_SUCCESS = 0
_DECRYPTOR_SUCCESS = 0

_MEDIA_TYPE_AUDIO = _DAVE_MEDIA_TYPE_AUDIO
_CODEC_OPUS = _DAVE_CODEC_OPUS


def _library_filename() -> tuple[str, ...]:
    if sys.platform == "win32":
        return ("libdave.dll", "dave.dll")
    if sys.platform == "darwin":
        return ("libdave.dylib", "libdave.1.dylib")
    return ("libdave.so", "libdave.so.1")


def _candidate_paths(explicit: str | os.PathLike[str] | None) -> list[str]:
    candidates: list[str] = []
    if explicit is not None:
        candidates.append(os.fspath(explicit))
    env_path = os.environ.get("LIBDAVE_PATH")
    if env_path:
        candidates.append(env_path)

    for filename in _library_filename():
        found = ctypes.util.find_library(filename.removesuffix(".dll").removesuffix(".so").removesuffix(".dylib"))
        if found:
            candidates.append(found)
        candidates.append(filename)

    # A small convenience for repository checkouts: ./libdave/bin/libdave.dll
    here = pathlib.Path(__file__).resolve().parents[3]
    for filename in _library_filename():
        candidates.append(str(here / "libdave" / "bin" / filename))
        candidates.append(str(here / "libdave" / filename))

    return list(dict.fromkeys(candidates))


_FailureCallback = ctypes.CFUNCTYPE(None, ctypes.c_char_p, ctypes.c_char_p, ctypes.c_void_p)


class LibdaveBackend:
    """A DAVE session implemented by Discord's official libdave."""

    __slots__ = (
        "_closed",
        "_decryptors",
        "_encryptor",
        "_failure_callback",
        "_failures",
        "_last_passthrough_expiry",
        "_lib",
        "_lock",
        "_passthrough",
        "_pending_ratchets",
        "_pending_transition",
        "_pending_version",
        "_ratchets",
        "_ready",
        "_session",
        "_ssrc",
        "_user_id",
    )

    def __init__(
        self,
        *,
        protocol_version: int,
        user_id: int,
        channel_id: int,
        library_path: str | os.PathLike[str] | None = None,
    ) -> None:
        self._lib = _load_library(library_path)
        _configure(self._lib)
        self._lock = threading.Lock()
        self._failures: list[str] = []
        self._failure_callback = _FailureCallback(self._on_failure)
        self._user_id = user_id
        self._ssrc = 0
        self._closed = False
        self._passthrough = True
        self._last_passthrough_expiry: float | None = None
        self._ready = False
        self._pending_transition: int | None = None
        self._pending_version = protocol_version
        self._ratchets: dict[int, ctypes.c_void_p] = {}
        self._pending_ratchets: dict[int, ctypes.c_void_p] = {}
        self._decryptors: dict[int, ctypes.c_void_p] = {}

        session = self._lib.daveSessionCreate(None, None, self._failure_callback, None)
        if not session:
            msg = "libdave failed to create a DAVE session"
            raise errors.DaveError(msg)
        self._session: ctypes.c_void_p = session

        self._lib.daveSessionInit(self._session, protocol_version, channel_id, str(user_id).encode())
        self._encryptor: ctypes.c_void_p = self._create_encryptor()

    # ------------------------------------------------------------------
    # Loading
    # ------------------------------------------------------------------
    @staticmethod
    def is_available(library_path: str | os.PathLike[str] | None = None) -> bool:
        try:
            _load_library(library_path)
        except OSError:
            return False
        return True

    # ------------------------------------------------------------------
    # Callbacks
    # ------------------------------------------------------------------
    def _on_failure(self, source: bytes | None, reason: bytes | None, _: int | None) -> None:
        message = f"libdave MLS failure from {source!r}: {reason!r}"
        with self._lock:
            self._failures.append(message)
        _LOGGER.warning(message)

    @property
    def failures(self) -> tuple[str, ...]:
        """Recent MLS failure messages reported by libdave."""
        with self._lock:
            return tuple(self._failures)

    # ------------------------------------------------------------------
    # Session state
    # ------------------------------------------------------------------
    @property
    def protocol_version(self) -> int:
        return int(self._lib.daveSessionGetProtocolVersion(self._session))

    @property
    def epoch(self) -> int | None:
        # The C API does not expose the epoch; libdave tracks it internally.
        return None

    @property
    def ready(self) -> bool:
        return self._ready and not self._closed

    @property
    def can_encrypt(self) -> bool:
        return bool(self._lib.daveEncryptorHasKeyRatchet(self._encryptor))

    @property
    def voice_privacy_code(self) -> str | None:
        # Not exposed by the C API.
        return None

    def set_ssrc(self, ssrc: int) -> None:
        """Associate the local SSRC with Opus in the libdave encryptor."""
        self._ssrc = ssrc
        self._lib.daveEncryptorAssignSsrcToCodec(self._encryptor, ssrc, _CODEC_OPUS)

    def set_external_sender(self, data: bytes) -> None:
        self._lib.daveSessionSetExternalSender(self._session, _bytes_buffer(data), len(data))

    def set_protocol_version(self, version: int) -> None:
        self._lib.daveSessionSetProtocolVersion(self._session, version)

    def add_recognized_user(self, user_id: int) -> None:
        self._lib.daveSessionAddRecognizedUser(self._session, str(user_id).encode())

    def remove_recognized_user(self, user_id: int) -> None:
        self._lib.daveSessionRemoveRecognizedUser(self._session, str(user_id).encode())

    def get_serialized_key_package(self) -> bytes:
        return self._read_owned_bytes(self._lib.daveSessionGetMarshalledKeyPackage, self._session)

    def process_proposals(
        self,
        operation: backend_module.ProposalsOperation,
        proposals: bytes,
        expected_user_ids: typing.Sequence[int] | None = None,  # noqa: ARG002
    ) -> backend_module.CommitWelcome | None:
        # libdave's C API has no operation argument: ``ProcessProposals`` reads a
        # TLS bool (the operation type) followed by the serialized proposals
        # vector. Re-add the byte that the gateway split off for the backend
        # abstraction.
        payload = bytes([int(operation)]) + proposals
        # libdave returns the commit and welcome concatenated in one buffer,
        # which is exactly the wire format expected by voice opcode 28.
        out = self._read_owned_bytes(
            self._lib.daveSessionProcessProposals, self._session, _bytes_buffer(payload), len(payload)
        )
        if not out:
            return None
        return backend_module.CommitWelcome(commit=out, welcome=None)

    def process_commit(self, commit: bytes) -> bool:
        result = self._lib.daveSessionProcessCommit(self._session, _bytes_buffer(commit), len(commit))
        if not result:
            msg = "libdave failed to process the MLS commit"
            raise errors.DaveError(msg)
        try:
            failed = bool(self._lib.daveCommitResultIsFailed(result))
            ignored = bool(self._lib.daveCommitResultIsIgnored(result))
            roster = self._read_roster(self._lib.daveCommitResultGetRosterMemberIds, result)
        finally:
            self._lib.daveCommitResultDestroy(result)
        if failed:
            msg = "libdave reported that the MLS commit is invalid"
            raise errors.DaveError(msg)
        if ignored:
            return False
        self._ready = True
        self._refresh_ratchets(roster)
        return True

    def process_welcome(
        self,
        welcome: bytes,
        recognized_user_ids: typing.Sequence[int] | None = None,  # noqa: ARG002
    ) -> None:
        result = self._lib.daveSessionProcessWelcome(self._session, _bytes_buffer(welcome), len(welcome))
        if not result:
            msg = "libdave failed to process the MLS welcome"
            raise errors.DaveError(msg)
        try:
            roster = self._read_roster(self._lib.daveWelcomeResultGetRosterMemberIds, result)
        finally:
            self._lib.daveWelcomeResultDestroy(result)
        self._ready = True
        self._refresh_ratchets(roster)

    def prepare_transition(self, transition_id: int, protocol_version: int) -> None:
        self._pending_transition = transition_id
        self._pending_version = protocol_version
        if transition_id == 0:
            self.execute_transition(transition_id)

    def execute_transition(self, transition_id: int) -> bool:
        if self._pending_transition is not None and self._pending_transition != transition_id:
            _LOGGER.debug("executing DAVE transition %s without a matching prepare", transition_id)
        self._pending_transition = None
        self._apply_ratchets()
        if self._pending_version == 0:
            self.set_passthrough_mode(True)
        return True

    def reset(self) -> None:
        self._lib.daveSessionReset(self._session)
        self._ready = False
        for handle in self._pending_ratchets.values():
            self._lib.daveKeyRatchetDestroy(handle)
        self._pending_ratchets.clear()
        for handle in self._ratchets.values():
            self._lib.daveKeyRatchetDestroy(handle)
        self._ratchets.clear()
        for handle in self._decryptors.values():
            self._lib.daveDecryptorDestroy(handle)
        self._decryptors.clear()
        self._lib.daveEncryptorDestroy(self._encryptor)
        self._encryptor = self._create_encryptor()
        self._passthrough = True
        self._last_passthrough_expiry = None

    # ------------------------------------------------------------------
    # Media
    # ------------------------------------------------------------------
    def encrypt_opus(self, frame: bytes) -> bytes:
        if self._closed:
            msg = "DAVE session is closed"
            raise errors.DaveError(msg)
        self._maybe_disable_passthrough()
        capacity = int(self._lib.daveEncryptorGetMaxCiphertextByteSize(self._encryptor, _MEDIA_TYPE_AUDIO, len(frame)))
        buffer = ctypes.create_string_buffer(max(capacity, len(frame) + 64))
        written = ctypes.c_size_t()
        code = int(
            self._lib.daveEncryptorEncrypt(
                self._encryptor,
                _MEDIA_TYPE_AUDIO,
                self._ssrc,
                _bytes_buffer(frame),
                len(frame),
                buffer,
                len(buffer),
                ctypes.byref(written),
            )
        )
        if code != _ENCRYPTOR_SUCCESS:
            msg = f"libdave failed to encrypt an Opus frame (code {code})"
            raise errors.DaveError(msg)
        return buffer.raw[: written.value]

    def decrypt(self, user_id: int, frame: bytes) -> bytes:
        if self._closed:
            msg = "DAVE session is closed"
            raise errors.DaveError(msg)
        self._maybe_disable_passthrough()
        decryptor = self._get_decryptor(user_id)
        capacity = int(self._lib.daveDecryptorGetMaxPlaintextByteSize(decryptor, _MEDIA_TYPE_AUDIO, len(frame)))
        buffer = ctypes.create_string_buffer(max(capacity, len(frame) + 64))
        written = ctypes.c_size_t()
        code = int(
            self._lib.daveDecryptorDecrypt(
                decryptor,
                _MEDIA_TYPE_AUDIO,
                _bytes_buffer(frame),
                len(frame),
                buffer,
                len(buffer),
                ctypes.byref(written),
            )
        )
        if code != _DECRYPTOR_SUCCESS:
            msg = f"libdave failed to decrypt a frame from user {user_id} (code {code})"
            raise errors.DaveError(msg)
        return buffer.raw[: written.value]

    def can_passthrough(self, user_id: int) -> bool:  # noqa: ARG002
        return self._passthrough

    def set_passthrough_mode(self, enabled: bool, expiry_seconds: int | None = None) -> None:
        self._passthrough = enabled
        self._lib.daveEncryptorSetPassthroughMode(self._encryptor, enabled)
        for decryptor in self._decryptors.values():
            self._lib.daveDecryptorTransitionToPassthroughMode(decryptor, enabled)
        if enabled and expiry_seconds is not None:
            self._last_passthrough_expiry = time.monotonic() + expiry_seconds
        else:
            self._last_passthrough_expiry = None

    def _maybe_disable_passthrough(self) -> None:
        expiry = self._last_passthrough_expiry
        if expiry is not None and time.monotonic() >= expiry:
            self.set_passthrough_mode(False)

    # ------------------------------------------------------------------
    # Key ratchets
    # ------------------------------------------------------------------
    def _refresh_ratchets(self, roster_user_ids: typing.Iterable[int] = ()) -> None:
        for handle in self._pending_ratchets.values():
            self._lib.daveKeyRatchetDestroy(handle)
        self._pending_ratchets.clear()

        for user_id in {self._user_id, *roster_user_ids}:
            handle = self._lib.daveSessionGetKeyRatchet(self._session, str(user_id).encode())
            if handle:
                self._pending_ratchets[user_id] = handle

    def _apply_ratchets(self) -> None:
        for user_id, handle in self._pending_ratchets.items():
            old = self._ratchets.get(user_id)
            self._ratchets[user_id] = handle
            if user_id == self._user_id:
                self._lib.daveEncryptorSetKeyRatchet(self._encryptor, handle)
                if self._pending_version > 0:
                    self._passthrough = False
                    self._lib.daveEncryptorSetPassthroughMode(self._encryptor, False)
            else:
                decryptor = self._get_decryptor(user_id)
                self._lib.daveDecryptorTransitionToKeyRatchet(decryptor, handle)
            if old is not None:
                self._lib.daveKeyRatchetDestroy(old)
        self._pending_ratchets.clear()

    def _get_decryptor(self, user_id: int) -> ctypes.c_void_p:
        decryptor = self._decryptors.get(user_id)
        if decryptor is None:
            decryptor = self._lib.daveDecryptorCreate()
            if not decryptor:
                msg = "libdave failed to create a media decryptor"
                raise errors.DaveError(msg)
            self._decryptors[user_id] = decryptor
            if self._passthrough:
                self._lib.daveDecryptorTransitionToPassthroughMode(decryptor, True)
            ratchet = self._ratchets.get(user_id)
            if ratchet:
                self._lib.daveDecryptorTransitionToKeyRatchet(decryptor, ratchet)
        return decryptor

    def _create_encryptor(self) -> ctypes.c_void_p:
        encryptor = self._lib.daveEncryptorCreate()
        if not encryptor:
            msg = "libdave failed to create a media encryptor"
            raise errors.DaveError(msg)
        if self._ssrc:
            self._lib.daveEncryptorAssignSsrcToCodec(encryptor, self._ssrc, _CODEC_OPUS)
        self._lib.daveEncryptorSetPassthroughMode(encryptor, True)
        return encryptor

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------
    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        for handle in self._pending_ratchets.values():
            self._lib.daveKeyRatchetDestroy(handle)
        self._pending_ratchets.clear()
        for handle in self._ratchets.values():
            self._lib.daveKeyRatchetDestroy(handle)
        self._ratchets.clear()
        for handle in self._decryptors.values():
            self._lib.daveDecryptorDestroy(handle)
        self._decryptors.clear()
        if self._encryptor:
            self._lib.daveEncryptorDestroy(self._encryptor)
            self._encryptor = ctypes.c_void_p()
        if self._session:
            self._lib.daveSessionDestroy(self._session)
            self._session = ctypes.c_void_p()

    def __del__(self) -> None:
        try:
            self.close()
        except Exception:  # noqa: S110
            pass

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def _read_owned_bytes(self, function: typing.Any, *args: typing.Any) -> bytes:  # noqa: ANN401
        pointer = ctypes.POINTER(ctypes.c_uint8)()
        length = ctypes.c_size_t()
        function(*args, ctypes.byref(pointer), ctypes.byref(length))
        if not pointer:
            return b""
        try:
            return ctypes.string_at(pointer, length.value)
        finally:
            self._lib.daveFree(pointer)

    def _read_roster(self, function: typing.Any, handle: ctypes.c_void_p) -> tuple[int, ...]:  # noqa: ANN401
        pointer = ctypes.POINTER(ctypes.c_uint64)()
        length = ctypes.c_size_t()
        function(handle, ctypes.byref(pointer), ctypes.byref(length))
        if not pointer:
            return ()
        try:
            return tuple(int(pointer[index]) for index in range(length.value))
        finally:
            self._lib.daveFree(pointer)


def _bytes_buffer(data: bytes) -> ctypes.Array[ctypes.c_uint8]:
    return (ctypes.c_uint8 * len(data)).from_buffer_copy(data) if data else (ctypes.c_uint8 * 0)()


def _load_library(path: str | os.PathLike[str] | None) -> ctypes.CDLL:
    errors_seen: list[str] = []
    for candidate in _candidate_paths(path):
        try:
            return ctypes.CDLL(candidate)
        except OSError as exc:
            errors_seen.append(f"{candidate}: {exc}")
    message = "could not load libdave. Attempted:\n" + "\n".join(errors_seen)
    raise OSError(message)


def _configure(lib: ctypes.CDLL) -> None:  # noqa: PLR0915
    """Declare the libdave C API signatures used by this backend."""
    c_void_p = ctypes.c_void_p
    c_size_p = ctypes.POINTER(ctypes.c_size_t)
    c_uint8_p = ctypes.POINTER(ctypes.c_uint8)

    lib.daveMaxSupportedProtocolVersion.argtypes = []
    lib.daveMaxSupportedProtocolVersion.restype = ctypes.c_uint16

    lib.daveFree.argtypes = [c_void_p]
    lib.daveFree.restype = None

    lib.daveSessionCreate.argtypes = [c_void_p, ctypes.c_char_p, _FailureCallback, c_void_p]
    lib.daveSessionCreate.restype = c_void_p
    lib.daveSessionDestroy.argtypes = [c_void_p]
    lib.daveSessionDestroy.restype = None
    lib.daveSessionInit.argtypes = [c_void_p, ctypes.c_uint16, ctypes.c_uint64, ctypes.c_char_p]
    lib.daveSessionInit.restype = None
    lib.daveSessionReset.argtypes = [c_void_p]
    lib.daveSessionReset.restype = None
    lib.daveSessionSetProtocolVersion.argtypes = [c_void_p, ctypes.c_uint16]
    lib.daveSessionSetProtocolVersion.restype = None
    lib.daveSessionGetProtocolVersion.argtypes = [c_void_p]
    lib.daveSessionGetProtocolVersion.restype = ctypes.c_uint16
    lib.daveSessionSetExternalSender.argtypes = [c_void_p, c_uint8_p, ctypes.c_size_t]
    lib.daveSessionSetExternalSender.restype = None
    lib.daveSessionAddRecognizedUser.argtypes = [c_void_p, ctypes.c_char_p]
    lib.daveSessionAddRecognizedUser.restype = None
    lib.daveSessionRemoveRecognizedUser.argtypes = [c_void_p, ctypes.c_char_p]
    lib.daveSessionRemoveRecognizedUser.restype = None
    lib.daveSessionProcessProposals.argtypes = [
        c_void_p,
        c_uint8_p,
        ctypes.c_size_t,
        ctypes.POINTER(c_uint8_p),
        c_size_p,
    ]
    lib.daveSessionProcessProposals.restype = None
    lib.daveSessionProcessCommit.argtypes = [c_void_p, c_uint8_p, ctypes.c_size_t]
    lib.daveSessionProcessCommit.restype = c_void_p
    lib.daveSessionProcessWelcome.argtypes = [c_void_p, c_uint8_p, ctypes.c_size_t]
    lib.daveSessionProcessWelcome.restype = c_void_p
    lib.daveSessionGetMarshalledKeyPackage.argtypes = [c_void_p, ctypes.POINTER(c_uint8_p), c_size_p]
    lib.daveSessionGetMarshalledKeyPackage.restype = None
    lib.daveSessionGetKeyRatchet.argtypes = [c_void_p, ctypes.c_char_p]
    lib.daveSessionGetKeyRatchet.restype = c_void_p

    lib.daveCommitResultIsFailed.argtypes = [c_void_p]
    lib.daveCommitResultIsFailed.restype = ctypes.c_bool
    lib.daveCommitResultIsIgnored.argtypes = [c_void_p]
    lib.daveCommitResultIsIgnored.restype = ctypes.c_bool
    c_uint64_p = ctypes.POINTER(ctypes.c_uint64)
    lib.daveCommitResultGetRosterMemberIds.argtypes = [c_void_p, ctypes.POINTER(c_uint64_p), c_size_p]
    lib.daveCommitResultGetRosterMemberIds.restype = None
    lib.daveWelcomeResultGetRosterMemberIds.argtypes = [c_void_p, ctypes.POINTER(c_uint64_p), c_size_p]
    lib.daveWelcomeResultGetRosterMemberIds.restype = None
    lib.daveCommitResultDestroy.argtypes = [c_void_p]
    lib.daveCommitResultDestroy.restype = None
    lib.daveWelcomeResultDestroy.argtypes = [c_void_p]
    lib.daveWelcomeResultDestroy.restype = None
    lib.daveKeyRatchetDestroy.argtypes = [c_void_p]
    lib.daveKeyRatchetDestroy.restype = None

    lib.daveEncryptorCreate.argtypes = []
    lib.daveEncryptorCreate.restype = c_void_p
    lib.daveEncryptorDestroy.argtypes = [c_void_p]
    lib.daveEncryptorDestroy.restype = None
    lib.daveEncryptorSetKeyRatchet.argtypes = [c_void_p, c_void_p]
    lib.daveEncryptorSetKeyRatchet.restype = None
    lib.daveEncryptorSetPassthroughMode.argtypes = [c_void_p, ctypes.c_bool]
    lib.daveEncryptorSetPassthroughMode.restype = None
    lib.daveEncryptorAssignSsrcToCodec.argtypes = [c_void_p, ctypes.c_uint32, ctypes.c_int]
    lib.daveEncryptorAssignSsrcToCodec.restype = None
    lib.daveEncryptorHasKeyRatchet.argtypes = [c_void_p]
    lib.daveEncryptorHasKeyRatchet.restype = ctypes.c_bool
    lib.daveEncryptorGetMaxCiphertextByteSize.argtypes = [c_void_p, ctypes.c_int, ctypes.c_size_t]
    lib.daveEncryptorGetMaxCiphertextByteSize.restype = ctypes.c_size_t
    lib.daveEncryptorEncrypt.argtypes = [
        c_void_p,
        ctypes.c_int,
        ctypes.c_uint32,
        c_uint8_p,
        ctypes.c_size_t,
        ctypes.c_void_p,
        ctypes.c_size_t,
        c_size_p,
    ]
    lib.daveEncryptorEncrypt.restype = ctypes.c_int

    lib.daveDecryptorCreate.argtypes = []
    lib.daveDecryptorCreate.restype = c_void_p
    lib.daveDecryptorDestroy.argtypes = [c_void_p]
    lib.daveDecryptorDestroy.restype = None
    lib.daveDecryptorTransitionToKeyRatchet.argtypes = [c_void_p, c_void_p]
    lib.daveDecryptorTransitionToKeyRatchet.restype = None
    lib.daveDecryptorTransitionToPassthroughMode.argtypes = [c_void_p, ctypes.c_bool]
    lib.daveDecryptorTransitionToPassthroughMode.restype = None
    lib.daveDecryptorGetMaxPlaintextByteSize.argtypes = [c_void_p, ctypes.c_int, ctypes.c_size_t]
    lib.daveDecryptorGetMaxPlaintextByteSize.restype = ctypes.c_size_t
    lib.daveDecryptorDecrypt.argtypes = [
        c_void_p,
        ctypes.c_int,
        c_uint8_p,
        ctypes.c_size_t,
        ctypes.c_void_p,
        ctypes.c_size_t,
        c_size_p,
    ]
    lib.daveDecryptorDecrypt.restype = ctypes.c_int


_ = _DAVE_CODEC_VP8  # kept for documentation of codec identifiers
