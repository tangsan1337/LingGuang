from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"

_FENCE_RE = re.compile(r"```.*?```", re.DOTALL)
_LINK_RE = re.compile(r"!?\[[^\]]*\]\(\s*([^)\s]+)")
_NAV_PAGE_RE = re.compile(r"[\w./-]+\.md")

_EXTERNAL_PREFIXES = ("http://", "https://", "mailto:", "tel:")


def _markdown_pages() -> list[Path]:
    return sorted(DOCS.rglob("*.md"))


def _broken_links(path: Path) -> list[str]:
    text = _FENCE_RE.sub("", path.read_text(encoding="utf-8"))
    broken: list[str] = []

    for target in _LINK_RE.findall(text):
        if target.startswith(_EXTERNAL_PREFIXES) or target.startswith("#"):
            continue

        if target.startswith("/"):
            broken.append(f"{target} (absolute path)")
            continue

        resolved = (path.parent / target.split("#", 1)[0]).resolve()

        if not resolved.exists():
            broken.append(target)

    return broken


@pytest.mark.parametrize("page", _markdown_pages(), ids=lambda page: page.relative_to(ROOT).as_posix())
def test_relative_links_resolve(page: Path) -> None:
    assert not _broken_links(page), f"broken links in {page.relative_to(ROOT)}"


def test_readme_links_resolve() -> None:
    assert not _broken_links(ROOT / "README.md")


def test_mkdocs_nav_references_existing_pages() -> None:
    nav = (ROOT / "mkdocs.yml").read_text(encoding="utf-8")
    referenced = set(_NAV_PAGE_RE.findall(nav))

    missing = sorted(page for page in referenced if not (DOCS / page).is_file())
    assert not missing, f"mkdocs.yml references missing pages: {missing}"


def test_every_page_is_in_the_nav() -> None:
    nav = (ROOT / "mkdocs.yml").read_text(encoding="utf-8")
    referenced = set(_NAV_PAGE_RE.findall(nav))

    unlisted = sorted(
        page.relative_to(DOCS).as_posix()
        for page in _markdown_pages()
        if page.relative_to(DOCS).as_posix() not in referenced
    )
    assert not unlisted, f"pages missing from the mkdocs nav: {unlisted}"
