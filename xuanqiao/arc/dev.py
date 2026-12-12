from __future__ import annotations

import ast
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

# How long the client is given to shut down before the process is replaced.
_RESTART_TIMEOUT: t.Final[float] = 10.0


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


def _defines_loader(path: Path) -> bool:
    """Return whether a source file declares an `@arc.loader` callback.

    The file is parsed instead of imported, so adding a random module to a watched
    directory cannot create clients or run application code as a side effect.
    """
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"))
    except (OSError, SyntaxError, UnicodeDecodeError):
        return False

    for node in tree.body:
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue

        for decorator in node.decorator_list:
            target = decorator.func if isinstance(decorator, ast.Call) else decorator

            if isinstance(target, ast.Name) and target.id == "loader":
                return True

            if isinstance(target, ast.Attribute) and target.attr == "loader":
                return True

    return False


class HotReloadHandle:
    """Handle returned by [`enable_hot_reload`][xuanqiao.arc.dev.enable_hot_reload].

    Call [`start`][xuanqiao.arc.dev.HotReloadHandle.start] to start watching for changes.
    Call [`stop`][xuanqiao.arc.dev.HotReloadHandle.stop] to stop watching for changes.
    """

    __slots__ = (
        "_client",
        "_debounce",
        "_guild_id",
        "_load_new",
        "_paths",
        "_poll",
        "_restart_argv",
        "_restart_on_unknown",
        "_restart_task",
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
        load_new_extensions: bool = True,
        force_polling: bool = False,
    ) -> None:
        self._client = client
        self._paths = paths
        self._debounce = debounce
        self._guild_id = guild_id
        self._sync = sync_commands
        self._restart_on_unknown = restart_on_unknown
        self._restart_argv = restart_argv
        self._load_new = load_new_extensions
        self._poll = force_polling
        self._stop = asyncio.Event()
        self._task: asyncio.Task[None] | None = None
        self._restart_task: asyncio.Task[None] | None = None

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

    def _is_watched(self, path: Path) -> bool:
        try:
            resolved = path.resolve()
        except OSError:
            return False

        for root in self._paths:
            try:
                if resolved.is_relative_to(root.resolve()):
                    return True
            except OSError:
                continue

        return False

    def _schedule_restart(self) -> None:
        """Shut the client down and replace the current process.

        [`xuanqiao.GatewayBot.close`][] cancels every task tracked by the client,
        including the watcher, so the shutdown runs in a task of its own that is not
        registered with the client.
        """
        logger.warning("Change is outside of a hot-reloadable extension; restarting the process")
        argv = list(self._restart_argv) if self._restart_argv is not None else [sys.executable, *sys.argv]
        self._stop.set()
        self._restart_task = asyncio.get_running_loop().create_task(self._shutdown_and_exec(argv))

    async def _shutdown_and_exec(self, argv: list[str]) -> None:
        app = self._client.app
        close = getattr(app, "close", None)

        if close is not None:
            try:
                await asyncio.wait_for(close(), timeout=_RESTART_TIMEOUT)
            except Exception:
                logger.exception("Failed to shut the client down before restarting")

        sys.stdout.flush()
        sys.stderr.flush()

        try:
            os.execv(argv[0], argv)
        except OSError:
            logger.exception("Failed to restart the process")

    async def _handle_changes(self, changes: set[tuple[t.Any, str]]) -> None:
        candidates: list[tuple[Path, str]] = []
        removed: set[str] = set()

        for _, raw_path in changes:
            path = Path(raw_path)

            if _is_ignored(path):
                continue

            module = _module_name(path)

            if module is None:
                continue

            candidates.append((path, module))

            if not path.exists():
                removed.add(module)

        if not candidates:
            return

        modules = {module for _, module in candidates}
        owners: set[str] = set()

        for module in modules:
            owners.update(self._find_owners(module))

        # An extension whose own file was deleted cannot be reloaded; unload it instead.
        unloaded = owners & removed
        owners -= unloaded

        for extension in sorted(unloaded):
            try:
                self._client.unload_extension(extension)
            except Exception:
                logger.exception("Failed to unload deleted extension '%s'", extension)

        loaded_new: set[str] = set()

        if self._load_new:
            for path, module in candidates:
                if module in removed or self._find_owners(module):
                    continue

                if not self._is_watched(path) or not path.is_file() or not _defines_loader(path):
                    continue

                try:
                    self._client.load_extension(module)
                except Exception:
                    logger.exception("Failed to load new extension '%s'", module)
                else:
                    loaded_new.add(module)

        if owners:
            try:
                self._client.reload_extensions(sorted(owners), modules=modules)
            except Exception:
                # A batch reload is all-or-nothing so that a syntax error cannot unload
                # a working extension. Fall back to one extension at a time to isolate
                # the broken file.
                logger.exception("Failed to reload extensions %s", sorted(owners))

                for extension in sorted(owners):
                    try:
                        self._client.reload_extension(extension, modules=modules)
                    except Exception:
                        logger.exception("Failed to reload extension '%s'", extension)

        if not owners and not unloaded and not loaded_new:
            if self._restart_on_unknown:
                self._schedule_restart()

            return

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
                force_polling=self._poll,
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
    load_new_extensions: bool = True,
    force_polling: bool = False,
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
    load_new_extensions : bool
        Whether new source files inside a watched directory that declare an
        `@arc.loader` callback should be loaded automatically.
    force_polling : bool
        Whether to poll the filesystem instead of watching for OS events. Use it on
        network drives, in containers or in WSL, where change notifications are often
        not delivered.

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
        load_new_extensions=load_new_extensions,
        force_polling=force_polling,
    )

    async def _start_watcher(_: Client[t.Any]) -> None:
        handle.start()

    client.add_startup_hook(_start_watcher)

    if client.is_started:
        handle.start()

    return handle
