from __future__ import annotations

import asyncio
import importlib
import importlib.util
import sys
import typing as t
from contextlib import suppress
from pathlib import Path

if t.TYPE_CHECKING:
    from xuanqiao.arc.abc.command import CommandBase
    from xuanqiao.arc.abc.plugin import PluginBase

__all__ = ("MISSING", "ExtensionState", "collect_extension_modules", "purge_modules", "remove_bytecode")

# Sentinel used to represent a dependency that did not exist before an extension set it.
MISSING: t.Final[t.Any] = object()


class ExtensionState:
    """Tracks everything a single extension registered with a client.

    The state is used to unload an extension without requiring the user to write an
    `@arc.unloader` callback.
    """

    __slots__ = ("commands", "dependencies", "modules", "plugins", "subscriptions", "tasks")

    def __init__(self) -> None:
        self.plugins: list[PluginBase[t.Any]] = []
        self.commands: list[CommandBase[t.Any, t.Any]] = []
        self.subscriptions: list[t.Callable[[], None]] = []
        self.dependencies: dict[type[t.Any], t.Any] = {}
        self.tasks: set[asyncio.Task[t.Any]] = set()
        self.modules: set[str] = set()


def collect_extension_modules(before: set[str]) -> set[str]:
    """Return project modules that were imported since the `before` snapshot.

    Only modules whose file lives inside the current working directory are returned.
    This keeps third-party and standard-library imports out of the extension's module
    set, which is later used to decide which modules a hot reload has to purge.
    """
    try:
        root = Path.cwd().resolve()
    except OSError:
        return set()

    result: set[str] = set()

    for name, module in tuple(sys.modules.items()):
        if name in before:
            continue

        file = getattr(module, "__file__", None)

        if not file:
            continue

        try:
            path = Path(file).resolve()
        except (OSError, ValueError):
            continue

        if root in path.parents:
            result.add(name)

    return result


def purge_modules(names: t.Iterable[str]) -> None:
    """Remove the given modules from `sys.modules` and invalidate import caches."""
    for name in names:
        sys.modules.pop(name, None)

    importlib.invalidate_caches()


def remove_bytecode(module_name: str) -> None:
    """Delete the cached bytecode for a module, if it has one.

    Python validates `.pyc` files using the source mtime (truncated to seconds) and its
    size. Two saves with the same size inside the same second can therefore keep a stale
    cache alive on some filesystems, so hot reload removes the cache explicitly.
    """
    module = sys.modules.get(module_name)

    if module is None:
        return

    file = getattr(module, "__file__", None)

    if not file or not file.endswith(".py"):
        return

    with suppress(Exception):
        Path(importlib.util.cache_from_source(file)).unlink(missing_ok=True)
