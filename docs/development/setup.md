# Development setup

## Requirements

- Python 3.11–3.15
- libopus (optional, for audio tests)
- libdave or davey (optional, for DAVE integration tests)
- ffmpeg (optional, for `FFmpegSource`)

## Install

```bash
python -m venv .venv
.venv/Scripts/python -m pip install -U pip
.venv/Scripts/python -m pip install -e ".[voice,dev]" pytest pytest-asyncio pytest-timeout pytest-cov pyright ruff
```

On Linux/macOS use `.venv/bin/python`.

The `dev` extra installs `watchfiles` for hot reload. Run the CLI with
`python -m xuanqiao`; see [Command line interface](cli.md).

## Docs

```bash
.venv/Scripts/python -m pip install -e ".[docs]"
.venv/Scripts/mkdocs build --strict
.venv/Scripts/mkdocs serve
```

`--strict` turns broken internal links, unknown pages and missing navigation entries into
errors. `tests/test_docs.py` checks the same links without building the site.

The API reference under `docs/reference/` is written by `tools/gen_ref_pages.py` from the
`on_pre_build` hook in `tools/docs_hooks.py` (the generated files are gitignored and only
rewritten when a module changes); the module list comes from `tools/ref_pages.py` and
updates automatically when a public module is added. `mkdocs-literate-nav` turns the
generated `SUMMARY.md` into the navigation section, and `mkdocstrings` renders the
docstrings. `tools/docs_hooks.py` only silences cross-reference warnings from inherited
docstrings.

The site is built in three languages with `mkdocs-static-i18n`: English at `/`, Russian at
`/ru/` and Simplified Chinese at `/zh/`. A translation is a file next to the English page
with a locale suffix, so `rest/index.md` becomes `rest/index.ru.md` and `rest/index.zh.md`.
Code blocks and link targets are never translated — `tests/test_docs.py` fails when a
translation changes either. The API reference is English-only because it is rendered from
docstrings, so the localized navigation links to the English reference section.

## Checks

```bash
.venv/Scripts/python -m pytest tests
.venv/Scripts/ruff check xuanqiao tests examples
.venv/Scripts/ruff format --check xuanqiao tests examples
.venv/Scripts/pyright
.venv/Scripts/python -m slotscheck xuanqiao  # optional
```

The project targets Pyright `strict`. New public APIs require complete annotations and
docstrings.

## Local integration bot

The repository does not track an integration bot. If you keep one at `testbot/`
locally, it is ignored by git and can exercise the framework end to end: Arc slash
commands, gateway events, the cache and the voice subsystem. Its token is read from
`testbot/.env`.

```bash
cp testbot/.env.example testbot/.env    # then set DISCORD_TOKEN
python -m pip install -r testbot/requirements.txt
python testbot/bot.py
```

## Project layout

```
xuanqiao/          core
xuanqiao/arc/      command framework
xuanqiao/alluka/   vendored DI
xuanqiao/voice/    voice subsystem
testbot/            local-only integration bot (gitignored)
examples/           runnable examples
tests/              unit tests
tools/              one-off migration scripts
docs/               documentation
```

## Adding a Discord endpoint

1. Confirm the endpoint and payloads in the official Discord API docs.
2. Add a route to `xuanqiao/internal/routes.py`.
3. Add the abstract method and docs to `xuanqiao/api/rest.py`.
4. Implement it in `xuanqiao/impl/rest.py`.
5. Add or update models and an entity-factory deserializer.
6. Add tests for payload construction and deserialisation.
7. Update `API_COVERAGE.md` with the source and test status.

## Adding an event

1. Add the immutable event class to the matching `xuanqiao/events/*.py`.
2. Add `deserialize_*` to `impl/event_factory.py` (and the abstract interface if it is
   part of the public factory API).
3. Add an `on_*` handler to `impl/event_manager.py` with the correct cache component and
   intent filter.
4. Export the class from `xuanqiao/events/__init__.py` (and the top-level package).
5. Add tests and update the coverage matrix.

## Migration script

`tools/bootstrap_rename.py` documents the mechanical Hikari/Arc → XuanQiao rename. It
is not part of the runtime and does not need to be run again.

## Project maintainer

**XuanQiao (玄桥)** is created and maintained by **TangSan**.

- **GitHub:** https://github.com/tangsan1337
- **Discord:** tangsan1337
- **Telegram:** [@tangsan1337](https://t.me/tangsan1337)
- **Email:** [danya.fominix@yandex.ru](mailto:danya.fominix@yandex.ru)

See [Contact](../contact.md) for support and security reports.
