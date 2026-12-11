# Contributing to XuanQiao (玄桥)

**Author & Maintainer: TangSan**

- **GitHub:** https://github.com/tangsan1337
- **Discord:** tangsan1337
- **Telegram:** [@tangsan1337](https://t.me/tangsan1337)
- **Email:** [danya.fominix@yandex.ru](mailto:danya.fominix@yandex.ru)

Thank you for contributing. XuanQiao is a strictly typed Discord framework built on
the Hikari core and the Arc command framework. Please keep the existing architecture and
attribution intact.

## Before you start

- Search existing issues before opening a new one.
- For a large change, open an issue or contact the maintainer first so the design can be
  agreed before implementation.
- Security issues must be reported privately by email, not in a public issue.

## Development workflow

```bash
python -m venv .venv
.venv/Scripts/python -m pip install -U pip
.venv/Scripts/python -m pip install -e ".[voice]" pytest pytest-asyncio pytest-timeout pytest-cov pyright ruff
.venv/Scripts/python -m pytest tests
.venv/Scripts/ruff check xuanqiao tests testbot
.venv/Scripts/ruff format --check xuanqiao tests testbot
.venv/Scripts/pyright xuanqiao/voice xuanqiao/impl/voice.py xuanqiao/api/voice.py testbot
```

On Linux/macOS use `.venv/bin/python`.

## Pull request checklist

- [ ] The change has tests, or an explanation why tests are not possible.
- [ ] `pytest tests` passes.
- [ ] `ruff check xuanqiao tests testbot` and `ruff format --check xuanqiao tests testbot` pass.
- [ ] The Pyright baseline has not increased. New and modified modules must be clean.
- [ ] `API_COVERAGE.md` is updated when a Discord API surface changes.
- [ ] Public APIs have complete type annotations and docstrings.
- [ ] Original Hikari, Hikari Arc and Alluka copyright notices are preserved.
- [ ] No unrelated refactoring is mixed into the pull request.

## Attribution policy

XuanQiao is a derived work:

- The Discord core is derived from [Hikari](https://github.com/hikari-py/hikari) by
  Nekokatt and davfsa.
- The command framework is derived from
  [Hikari Arc](https://github.com/hypergonial/hikari-arc) by hypergonial.
- Dependency injection vendors [Alluka](https://github.com/FasterSpeeding/Alluka) by
  FasterSpeeding.

Do not remove or rewrite the original copyright notices, licence headers or the files in
[`licenses/`](licenses/). New files created for XuanQiao use the
`Copyright (c) 2026-present, TangSan` header. Files inherited from upstream keep their
original headers.

## Code style

- Python 3.11+ syntax, `from __future__ import annotations` where appropriate.
- Pyright `strict` for new code.
- Ruff `ALL` with the repository configuration.
- Prefer small, typed interfaces over deep inheritance.
- Do not add `Any` or `# type: ignore` to silence errors. Isolate a narrow ignore with a
  comment only when a third-party stub is demonstrably wrong.

## Contact

Use Telegram for quick questions and GitHub issues for tracked work. There is no official
Discord server; the Discord username is a contact handle only.
