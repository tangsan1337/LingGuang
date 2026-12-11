# Testing

## Unit tests

```bash
python -m pytest tests -q
```

The suite covers core models, serialisation, REST payloads, events, Arc commands and
the voice transport/media/audio/DAVE layers.

## Voice tests

```bash
python -m pytest tests/voice -q
```

Some tests are skipped unless native dependencies are available:

| Dependency | Tests |
|---|---|
| `cryptography` | AES-256-GCM transport encryption |
| `pynacl` | XChaCha20-Poly1305 transport encryption |
| libopus (`XUANQIAO_OPUS_PATH`) | Opus encode/decode and player |
| `davey` | DAVE backend basics |
| libdave (`LIBDAVE_PATH`) | official DAVE backend |

CI installs the Python dependencies and runs the pure-Python tests. Native integration
jobs are expected to provide libopus/libdave.

## Live Discord integration

A complete voice test needs a real guild and two clients:

1. Connect two bots (or a bot and a user) to the same voice channel.
2. One client plays a known tone.
3. The other records PCM through an audio sink.
4. Assert non-silent frames and that `dave_protocol_version == 1`.
5. Verify the privacy code matches on both clients.
6. Join/leave a third participant and assert the MLS epoch transitions without dropped
   audio beyond the grace period.

This test cannot run in a normal unit CI because it requires Discord credentials. Track
it as a release checklist item and record the API date and voice gateway version in the
coverage matrix.

## Static checks

```bash
ruff check xuanqiao tests testbot
pyright xuanqiao/voice xuanqiao/impl/voice.py xuanqiao/api/voice.py testbot
```

The voice subsystem and the new voice integration are Pyright `strict` clean. The
inherited Hikari core has a known Pyright baseline (Hikari's own upstream pipeline
states that it is not yet 100% Pyright-compatible). Do not increase that baseline; new
and modified modules must be clean, and inherited errors should be fixed incrementally.

Do not suppress errors to make CI pass. If a third-party stub is wrong, isolate the
ignore at the narrowest possible line with a comment explaining why.
