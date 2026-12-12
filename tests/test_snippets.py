from __future__ import annotations

import re
import textwrap
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"

_SNIPPET_RE = re.compile(r"^```(?:python|py)[ \t]*\n(.*?)^```[ \t]*$", re.MULTILINE | re.DOTALL)

_SKIP_MARKER = "# snippet: skip"


def _pages() -> list[Path]:
    return sorted([ROOT / "README.md", *DOCS.rglob("*.md")])


def _snippets(path: Path) -> list[tuple[int, str]]:
    text = path.read_text(encoding="utf-8")
    return [
        (text.count("\n", 0, match.start()) + 1, match.group(1))
        for match in _SNIPPET_RE.finditer(text)
        if _SKIP_MARKER not in match.group(1)
    ]


def _compile(source: str, location: str) -> None:
    try:
        compile(source, location, "exec")
        return
    except SyntaxError as error:
        # Examples often use `await` at the top level. Wrapping the snippet in an async
        # function accepts that while still rejecting real syntax errors.
        wrapped = "async def __snippet__():\n" + textwrap.indent(source, "    ")

        try:
            compile(wrapped, location, "exec")
        except SyntaxError:
            raise AssertionError(f"{location}: invalid Python snippet:\n{source}") from error


@pytest.mark.parametrize("page", _pages(), ids=lambda page: page.relative_to(ROOT).as_posix())
def test_python_snippets_compile(page: Path) -> None:
    for line, source in _snippets(page):
        _compile(source, f"{page.relative_to(ROOT)}:{line}")


def test_snippets_are_found() -> None:
    assert sum(len(_snippets(page)) for page in _pages()) > 20
