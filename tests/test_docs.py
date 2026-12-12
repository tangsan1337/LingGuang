from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"

_FENCE_RE = re.compile(r"```.*?```", re.DOTALL)
_LINK_RE = re.compile(r"!?\[[^\]]*\]\(\s*([^)\s]+)")
_NAV_PAGE_RE = re.compile(r"[\w./-]+\.md")
_SUMMARY_LINK_RE = re.compile(r"\]\(([^)]+\.md)\)")
_MODULE_HEADING_RE = re.compile(r"^# `([\w.]+)`$", re.MULTILINE)

_EXTERNAL_PREFIXES = ("http://", "https://", "mailto:", "tel:")

# Every hand-written page is translated into these locales; the generated API
# reference is English-only because it is rendered from docstrings.
LOCALES: tuple[str, ...] = ("ru", "zh")

_REFERENCE_DIR = (DOCS / "reference").resolve()


def _reference_pages() -> set[Path]:
    return {page.resolve() for page in (DOCS / "reference").rglob("*.md") if page.name != "SUMMARY.md"}


def _markdown_pages() -> list[Path]:
    return sorted(DOCS.rglob("*.md"))


def _locale_page(page: Path, locale: str) -> Path:
    return page.with_name(f"{page.name.removesuffix('.md')}.{locale}.md")


def _strip_locale(page: Path) -> Path:
    """Map ``index.ru.md`` back to ``index.md``."""
    for locale in LOCALES:
        suffix = f".{locale}.md"

        if page.name.endswith(suffix):
            return page.with_name(f"{page.name.removesuffix(suffix)}.md")

    return page


def _default_pages() -> list[Path]:
    return sorted(
        page
        for page in _markdown_pages()
        if _strip_locale(page) == page and _REFERENCE_DIR not in page.resolve().parents
    )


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

        if _REFERENCE_DIR in resolved.parents:
            if resolved not in _reference_pages():
                broken.append(f"{target} (unknown generated page)")

            continue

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

    missing = sorted(page for page in referenced if page != "SUMMARY.md" and not (DOCS / page).is_file())
    assert not missing, f"mkdocs.yml references missing pages: {missing}"


def test_every_page_is_in_the_nav() -> None:
    nav = (ROOT / "mkdocs.yml").read_text(encoding="utf-8")
    referenced = set(_NAV_PAGE_RE.findall(nav))

    unlisted = sorted(
        page.relative_to(DOCS).as_posix()
        for page in _default_pages()
        if page.relative_to(DOCS).as_posix() not in referenced
    )
    assert not unlisted, f"pages missing from the mkdocs nav: {unlisted}"


def test_every_page_is_translated() -> None:
    missing = sorted(
        f"{page.relative_to(DOCS).as_posix()} -> .{locale}.md"
        for page in _default_pages()
        for locale in LOCALES
        if not _locale_page(page, locale).is_file()
    )
    assert not missing, f"pages missing a translation: {missing}"


def test_translations_have_a_default_page() -> None:
    orphans = sorted(
        page.relative_to(DOCS).as_posix()
        for page in _markdown_pages()
        if _strip_locale(page) != page and not _strip_locale(page).is_file()
    )
    assert not orphans, f"translations without an English page: {orphans}"


@pytest.mark.parametrize("locale", LOCALES)
@pytest.mark.parametrize("page", _default_pages(), ids=lambda page: page.relative_to(ROOT).as_posix())
def test_translation_keeps_code_blocks(page: Path, locale: str) -> None:
    translation = _locale_page(page, locale)
    source_blocks = _FENCE_RE.findall(page.read_text(encoding="utf-8"))
    translated_blocks = _FENCE_RE.findall(translation.read_text(encoding="utf-8"))

    assert len(translated_blocks) == len(source_blocks), f"{translation.relative_to(ROOT)}: code block count differs"
    assert translated_blocks == source_blocks, f"{translation.relative_to(ROOT)}: code blocks were modified"


def test_reference_summary_lists_every_page() -> None:
    summary = (DOCS / "reference" / "SUMMARY.md").read_text(encoding="utf-8")
    listed = {(DOCS / "reference" / target).resolve() for target in _SUMMARY_LINK_RE.findall(summary)}
    pages = _reference_pages()

    assert pages, "the generated API reference is empty"
    assert not pages - listed, (
        "reference pages missing from SUMMARY.md: "
        f"{sorted(page.relative_to(DOCS).as_posix() for page in pages - listed)}"
    )
    assert not listed - pages, (
        f"SUMMARY.md links to missing pages: {sorted(page.relative_to(DOCS).as_posix() for page in listed - pages)}"
    )


def test_reference_pages_point_at_existing_modules() -> None:
    missing = sorted(
        module
        for page in _reference_pages()
        for module in _MODULE_HEADING_RE.findall(page.read_text(encoding="utf-8"))
        if not _module_file(module).is_file()
    )
    assert not missing, f"reference pages point at missing modules: {missing}"


def _module_file(module: str) -> Path:
    parts = module.split(".")
    package = ROOT.joinpath(*parts).with_suffix(".py")

    if package.is_file():
        return package

    return ROOT.joinpath(*parts, "__init__.py")
