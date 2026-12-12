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

## Documentation tests

```bash
python -m pytest tests/test_docs.py tests/test_snippets.py -q
```

`tests/test_docs.py` verifies that every relative link in `README.md` and `docs/`
resolves, that links into the generated API reference point at a real module, that
`mkdocs.yml` only references existing pages, and that every page is listed in the
navigation. It also checks that every English page has a `*.ru.md` and `*.zh.md`
translation, and that translations keep their code blocks byte-for-byte identical to the
English source.

`tests/test_snippets.py` compiles every `python` code block in the README and `docs/`, so
a broken example fails the suite instead of the site. Top-level `await` is accepted by
wrapping the snippet in an async function; add `# snippet: skip` inside a block that is
intentionally not valid Python.

CI additionally runs `mkdocs build --strict`, which also builds and validates the
generated API reference.

## Hot reload tests

`tests/arc/test_watchfiles_e2e.py` starts a real bot process, edits an extension and
checks that the running process reloads it. It is skipped unless the `dev` extra is
installed:

```bash
python -m pip install -e ".[dev]"
python -m pytest tests/arc -q
```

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
ruff check xuanqiao tests examples
pyright xuanqiao/voice xuanqiao/impl/voice.py xuanqiao/api/voice.py
```

The voice subsystem is Pyright `strict` clean. The inherited Hikari core has a known
Pyright baseline (Hikari's own upstream pipeline states that it is not yet 100%
Pyright-compatible). Do not increase that baseline; new
and modified modules must be clean, and inherited errors should be fixed incrementally.

Do not suppress errors to make CI pass. If a third-party stub is wrong, isolate the
ignore at the narrowest possible line with a comment explaining why.
