# DAVE end-to-end encryption

Since **1 March 2026** Discord only supports E2EE calls for non-stage voice and video.
Clients and bots without DAVE are refused with close code `4017`. XuanQiao therefore
implements DAVE as a required part of voice, not an optional extra.

## Scope

DAVE encrypts **Opus frames** end to end. Transport encryption (AEAD AES-256-GCM or
XChaCha20-Poly1305) is still applied to every RTP packet. The two layers are
independent and both are implemented:

1. DAVE encrypts the Opus payload for group members.
2. Transport encryption protects the complete RTP packet between the client and the
   Discord SFU.

## Protocol version

XuanQiao offers `max_dave_protocol_version = 1` in `Identify`. Discord may choose a
lower version; version 0 means transport-only encryption. XuanQiao retains
compatibility with version 0 for stage channels and downgrade transitions, but never
silently downgrades a call that Discord requires to be E2EE: a server-negotiated
version 0 on a DAVE-enabled connection is logged as a warning. The voice gateway
version (`v=8`) and the DAVE protocol version (`1`) are independent numbers; E2EE
support is advertised through `max_dave_protocol_version`, not through `v`.

## Backends

Two interchangeable backends implement `xuanqiao.voice.dave.DaveBackend`:

### libdave (official)

Discord's C++ implementation, loaded through `ctypes` from `dave.h`. Set
`LIBDAVE_PATH` or pass `DaveConfig(library_path=...)`. Prebuilt release artifacts are
available at <https://github.com/discord/libdave/releases>.

The binding manages:

- `daveSessionCreate/Init/Reset/SetProtocolVersion`
- external sender and recognized users
- key packages, proposals, commits and welcomes
- per-user key ratchets
- encryptor/decryptor creation, passthrough and media encryption
- roster IDs and MLS failure callbacks

No cryptographic primitive is implemented by XuanQiao; every operation is delegated to
libdave.

### davey

A maintained Rust implementation built on OpenMLS, distributed as wheels for CPython
3.8–3.15 on Windows, macOS and Linux. It ships with XuanQiao's `voice` extra
(`pip install -e ".[voice]"` from the repository).

Selection:

```python
from xuanqiao.voice import DaveConfig

config = DaveConfig(backend="auto")           # libdave if configured, else davey
config = DaveConfig(backend="libdave", library_path="/opt/libdave/libdave.so")
config = DaveConfig(backend="davey")
```

If no backend is available, `create_backend` raises `DaveUnavailableError`. The voice
gateway then closes with `4017`; audio frames are never sent in plaintext.

## Session flow

1. `Session Description` provides `dave_protocol_version`.
2. On version > 0, XuanQiao creates a backend and sends an MLS key package
   (opcode 26).
3. The gateway supplies an external sender (opcode 25, binary).
4. Proposals (opcode 27) are appended/revoked; the result is sent as opcode 28
   (`commit || welcome`).
5. Commits (opcode 29) and welcomes (opcode 30) are processed, then a transition is
   prepared and `Transition Ready` (opcode 23) is sent.
6. `Execute Transition` (opcode 22) applies the new key ratchets.
7. On downgrade (`Prepare Transition`, version 0), passthrough mode is enabled; when
   upgrading again it is disabled after a 10-second grace period.

Recognized users are tracked from `Clients Connect` (opcode 11), `Client Disconnect`
(opcode 13) and the local user ID, and passed to the backend for proposal validation.

## Frame format

DAVE v1 Opus frames use:

- AES-128-GCM ciphertext
- 8-byte truncated authentication tag
- ULEB128 nonce
- empty unencrypted ranges for audio
- 1-byte supplemental data size
- `0xFAFA` magic marker

XuanQiao never parses or reimplements this format; the backend handles it. This is
important for compatibility with future protocol versions.

## Privacy codes

`DaveBackend.voice_privacy_code` (and `connection.privacy_code`) exposes the group's
displayable privacy code when the backend supports it. `davey` exposes it; the libdave
C API does not currently.

## Stage channels

Discord documents stage channels as exempt from mandatory E2EE. Pass
`enable_dave=False` when connecting to a stage channel only. For every other channel
the default is `True` and must stay enabled.

## Testing

- Unit tests cover backend selection, failure-closed behaviour, key package creation and
  passthrough rules.
- When `LIBDAVE_PATH` points at a real libdave build, integration tests load the library,
  create a session, generate a key package and exercise passthrough encryption.
- A full MLS group exchange requires two or more live clients and is performed against a
  Discord test guild; see [`docs/development/testing.md`](../development/testing.md).

## References

- <https://daveprotocol.com/>
- <https://github.com/discord/dave-protocol>
- <https://github.com/discord/libdave>
