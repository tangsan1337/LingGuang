from __future__ import annotations

import asyncio
import importlib
import importlib.util
import logging
import os
import sys
import typing as t
from pathlib import Path

if t.TYPE_CHECKING:
    from xuanqiao.arc.abc.client import Client

__all__ = ("HotReloadHandle", "enable_hot_reload")

logger = logging.getLogger(__name__)

_IGNORED_PARTS: t.Final[frozenset[str]] = frozenset(
    {
        ".git",
        ".hg",
        ".nox",
        ".pytest_cache",
        ".venv",
        "__pycache__",
        "node_modules",
        "site-packages",
        "venv",
    }
)

_IGNORED_SUFFIXES: t.Final[frozenset[str]] = frozenset({".pyc", ".pyo"})


def _is_ignored(path: Path) -> bool:
    return path.suffix in _IGNORED_SUFFIXES or any(part in _IGNORED_PARTS for part in path.parts)


def _module_name(path: Path) -> str | None:
    """Convert a file path into an importable module name, if it is a project module."""
    if path.suffix != ".py":
        return None

    try:
        relative = path.resolve().relative_to(Path.cwd().resolve())
    except (OSError, ValueError):
        return None

    parts = list(relative.with_suffix("").parts)

    if parts and parts[-1] == "__init__":
        parts.pop()

    return ".".join(parts) or None


class HotReloadHandle:
    """Handle returned by [`enable_hot_reload`][xuanqiao.arc.dev.enable_hot_reload].

    Call [`stop`][xuanqiao.arc.dev.HotReloadHandle.stop] to stop watching for changes.
    """

    __slots__ = (
        "_client",
        "_debounce",
        "_guild_id",
        "_paths",
        "_restart_argv",
        "_restart_on_unknown",
        "_stop",
        "_sync",
        "_task",
    )

    def __init__(
        self,
        client: Client[t.Any],
        paths: tuple[Path, ...],
        *,
        debounce: float,
        guild_id: int | None,
        sync_commands: bool,
        restart_on_unknown: bool,
        restart_argv: t.Sequence[str] | None,
    ) -> None:
        self._client = client
        self._paths = paths
        self._debounce = debounce
        self._guild_id = guild_id
        self._sync = sync_commands
        self._restart_on_unknown = restart_on_unknown
        self._restart_argv = restart_argv
        self._stop = asyncio.Event()
        self._task: asyncio.Task[None] | None = None

    def start(self) -> None:
        """Start the file watcher if it is not running yet."""
        if self._task is None:
            self._task = self._client.create_task(self._watch())

    def stop(self) -> None:
        """Stop the file watcher."""
        self._stop.set()

        if self._task is not None:
            self._task.cancel()
            self._task = None

    async def wait(self) -> None:
        """Wait until the file watcher stops."""
        if self._task is not None:
            await self._task

    def _find_owners(self, module: str) -> set[str]:
        client = self._client
        loaded: list[str] = list(getattr(client, "_loaded_extensions", ()))
        states: dict[str, t.Any] = getattr(client, "_extension_states", {})

        owners = {path for path in loaded if module == path or module.startswith(path + ".")}

        for path, state in states.items():
            if module in state.modules:
                owners.add(path)

        return owners

    def _restart(self) -> None:
        logger.warning("Change is outside of a hot-reloadable extension; restarting the process")
        sys.stdout.flush()
        sys.stderr.flush()
        argv = list(self._restart_argv) if self._restart_argv is not None else [sys.executable, *sys.argv]
        os.execv(argv[0], argv)

    async def _handle_changes(self, changes: set[tuple[t.Any, str]]) -> None:
        modules: set[str] = set()

        for _, raw_path in changes:
            path = Path(raw_path)

            if _is_ignored(path):
                continue

            module = _module_name(path)

            if module is not None:
                modules.add(module)

        if not modules:
            return

        owners: set[str] = set()

        for module in modules:
            owners.update(self._find_owners(module))

        if not owners:
            if self._restart_on_unknown:
                self._restart()

            return

        for extension in sorted(owners):
            try:
                self._client.reload_extension(extension, modules=modules)
            except Exception:
                logger.exception("Failed to reload extension '%s'", extension)

        if self._sync and self._client.application is not None:
            try:
                await self._client.resync_commands(guild=self._guild_id)
            except Exception:
                logger.exception("Failed to sync commands after hot reload")

    async def _watch(self) -> None:
        watchfiles = importlib.import_module("watchfiles")

        try:
            async for changes in watchfiles.awatch(
                *self._paths,
                debounce=max(int(self._debounce * 1000), 10),
                stop_event=self._stop,
            ):
                await self._handle_changes(set(changes))
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Hot reload watcher stopped unexpectedly")


def enable_hot_reload(
    client: Client[t.Any],
    *,
    paths: t.Sequence[str | Path] = (),
    debounce: float = 0.3,
    guild_id: int | None = None,
    sync_commands: bool = True,
    restart_on_unknown: bool = False,
    restart_argv: t.Sequence[str] | None = None,
) -> HotReloadHandle:
    """Watch extension files and reload them without restarting the bot.

    Only modules loaded with [`Client.load_extension`][xuanqiao.arc.abc.client.Client.load_extension]
    (or [`Client.load_extensions_from`][xuanqiao.arc.abc.client.Client.load_extensions_from]) are
    reloaded in-process. Changes to other files either do nothing or, when
    `restart_on_unknown` is set, restart the process.

    Parameters
    ----------
    client : Client[t.Any]
        The client whose extensions should be reloaded.
    paths : t.Sequence[str | Path]
        Directories to watch. Defaults to `extensions` in the current working directory.
    debounce : float
        Delay in seconds used to group rapid file changes together.
    guild_id : int | None
        If provided, commands are synced to this guild after a reload. Guild commands
        update instantly, whereas global commands can take up to an hour to propagate.
    sync_commands : bool
        Whether to sync commands after a successful reload.
    restart_on_unknown : bool
        Whether changes outside of a reloadable extension should restart the process.
    restart_argv : t.Sequence[str] | None
        Full argv (including the executable) used to restart the process. Defaults to
        the current interpreter and `sys.argv`.

    Returns
    -------
    HotReloadHandle
        A handle that can be used to stop watching.

    Raises
    ------
    RuntimeError
        If the optional `watchfiles` dependency is not installed, or if a watched path
        does not exist.

    Example
    --------
    ```py
    import xuanqiao.arc as arc

    client = arc.GatewayClient(bot)
    client.load_extensions_from("extensions")

    arc.dev.enable_hot_reload(client, paths=["extensions"])
    client.start()
    ```
    """
    if importlib.util.find_spec("watchfiles") is None:
        msg = 'Hot reload requires the optional `watchfiles` dependency. Install it with: pip install "xuanqiao[dev]"'
        raise RuntimeError(msg)

    watched = tuple(Path(path) for path in paths) or (Path.cwd() / "extensions",)

    for path in watched:
        if not path.exists():
            msg = f"Hot reload path does not exist: '{path}'"
            raise RuntimeError(msg)

    handle = HotReloadHandle(
        client,
        watched,
        debounce=debounce,
        guild_id=guild_id,
        sync_commands=sync_commands,
        restart_on_unknown=restart_on_unknown,
        restart_argv=restart_argv,
    )

    async def _start_watcher(_: Client[t.Any]) -> None:
        handle.start()

    client.add_startup_hook(_start_watcher)

    if client.is_started:
        handle.start()

    return handle
