# Copyright (c) 2026-present, TangSan
# SPDX-License-Identifier: MIT
"""MkDocs hook used when building the documentation site.

The API reference renders the docstrings of the whole public API, including the
inherited Hikari core. Many of those docstrings use mkdocstrings cross-references
(`[`xuanqiao.something`][]`) to private helpers and inherited members that are
intentionally not rendered, which would produce thousands of "Could not find
cross-reference target" warnings and fail `mkdocs build --strict`.

Relative links written by hand are still checked by `tests/test_docs.py`, and
MkDocs still reports every other warning.
"""

from __future__ import annotations

import logging

_CROSSREF_MESSAGE = "Could not find cross-reference target"


class _DropUnresolvedCrossrefs(logging.Filter):
    """Silence cross-reference warnings from inherited docstrings."""

    def filter(self, record: logging.LogRecord) -> bool:
        return _CROSSREF_MESSAGE not in record.getMessage()


for _logger_name in (
    "mkdocs.plugins.mkdocs_autorefs._internal.plugin",
    "mkdocs.plugins.mkdocs_autorefs._internal.references",
):
    logging.getLogger(_logger_name).addFilter(_DropUnresolvedCrossrefs())
