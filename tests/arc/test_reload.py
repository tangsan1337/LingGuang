from __future__ import annotations

import asyncio
import sys
import textwrap
import typing as t
from pathlib import Path

import pytest

import xuanqiao
from xuanqiao import arc
from xuanqiao.arc.dev import HotReloadHandle

from mock_client import MockClient


class Token:
    pass


def _client() -> MockClient:
    return MockClient(object())


def _write(path: Path, source: str) -> None:
    path.write_text(textwrap.dedent(source), encoding="utf-8")


@pytest.fixture
def module(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> t.Iterator[str]:
    monkeypatch.chdir(tmp_path)
    monkeypatch.syspath_prepend(str(tmp_path))
    name = f"ext_{tmp_path.name}_{id(tmp_path)}".replace("-", "_")
    yield name
    for loaded in tuple(sys.modules):
        if loaded == name or loaded.startswith(name + "."):
            del sys.modules[loaded]


def test_reload_replaces_plugin_and_commands(module: str, tmp_path: Path) -> None:
    path = tmp_path / f"{module}.py"
    _write(
        path,
        f"""
        import xuanqiao
        from xuanqiao import arc

        plugin = arc.GatewayPlugin("test_plugin")

        @plugin.include
        @arc.slash_command("one", "First version")
        async def one(ctx: arc.GatewayContext) -> None:
            await ctx.respond("one")

        @arc.loader
        def loader(client: arc.GatewayClient) -> None:
            client.add_plugin(plugin)
        """,
    )

    client = _client()
    client.load_extension(module)

    assert set(client._slash_commands) == {"one"}
    assert len(client.plugins) == 1

    _write(
        path,
        f"""
        import xuanqiao
        from xuanqiao import arc

        plugin = arc.GatewayPlugin("test_plugin")

        @plugin.include
        @arc.slash_command("two", "Second version")
        async def two(ctx: arc.GatewayContext) -> None:
            await ctx.respond("two")

        @arc.loader
        def loader(client: arc.GatewayClient) -> None:
            client.add_plugin(plugin)
        """,
    )

    client.reload_extension(module)

    assert set(client._slash_commands) == {"two"}
    assert len(client.plugins) == 1
    assert client._loaded_extensions == [module]


def test_reload_restores_type_dependencies(module: str, tmp_path: Path) -> None:
    path = tmp_path / f"{module}.py"
    _write(
        path,
        f"""
        from xuanqiao import arc

        from test_reload import Token

        @arc.loader
        def loader(client: arc.GatewayClient) -> None:
            client.set_type_dependency(Token, "from extension")
        """,
    )

    client = _client()
    client.set_type_dependency(Token, "original")
    client.load_extension(module)

    assert client.get_type_dependency(Token) == "from extension"

    _write(
        path,
        """
        from xuanqiao import arc

        @arc.loader
        def loader(client: arc.GatewayClient) -> None:
            pass
        """,
    )

    client.reload_extension(module)

    assert client.get_type_dependency(Token) == "original"


@pytest.mark.asyncio
async def test_reload_cancels_extension_tasks(module: str, tmp_path: Path) -> None:
    path = tmp_path / f"{module}.py"
    _write(
        path,
        """
        import asyncio

        from xuanqiao import arc

        async def _forever() -> None:
            await asyncio.sleep(3600)

        @arc.loader
        def loader(client: arc.GatewayClient) -> None:
            client.create_task(_forever())
        """,
    )

    client = _client()
    client.load_extension(module)

    [task] = tuple(client._tasks)

    _write(
        path,
        """
        from xuanqiao import arc

        @arc.loader
        def loader(client: arc.GatewayClient) -> None:
            pass
        """,
    )

    client.reload_extension(module)
    await asyncio.sleep(0)

    assert task.done()
    assert task.cancelled()


def test_syntax_error_keeps_old_extension(module: str, tmp_path: Path) -> None:
    path = tmp_path / f"{module}.py"
    _write(
        path,
        """
        from xuanqiao import arc

        plugin = arc.GatewayPlugin("test_plugin")

        @plugin.include
        @arc.slash_command("one", "First version")
        async def one(ctx: arc.GatewayContext) -> None:
            await ctx.respond("one")

        @arc.loader
        def loader(client: arc.GatewayClient) -> None:
            client.add_plugin(plugin)
        """,
    )

    client = _client()
    client.load_extension(module)
    path.write_text("def broken(:\n", encoding="utf-8")

    with pytest.raises(SyntaxError):
        client.reload_extension(module)

    assert set(client._slash_commands) == {"one"}
    assert len(client.plugins) == 1
    assert client._loaded_extensions == [module]


def test_loader_failure_rolls_back(module: str, tmp_path: Path) -> None:
    path = tmp_path / f"{module}.py"
    _write(
        path,
        """
        from xuanqiao import arc

        plugin = arc.GatewayPlugin("test_plugin")

        @plugin.include
        @arc.slash_command("one", "First version")
        async def one(ctx: arc.GatewayContext) -> None:
            await ctx.respond("one")

        @arc.loader
        def loader(client: arc.GatewayClient) -> None:
            client.add_plugin(plugin)
            raise RuntimeError("boom")
        """,
    )

    client = _client()

    with pytest.raises(RuntimeError, match="boom"):
        client.load_extension(module)

    assert client.plugins == {}
    assert client._slash_commands == {}
    assert client._loaded_extensions == []


@pytest.mark.asyncio
async def test_watcher_reloads_extension(module: str, tmp_path: Path) -> None:
    path = tmp_path / f"{module}.py"
    _write(
        path,
        """
        from xuanqiao import arc

        plugin = arc.GatewayPlugin("test_plugin")

        @plugin.include
        @arc.slash_command("one", "First version")
        async def one(ctx: arc.GatewayContext) -> None:
            await ctx.respond("one")

        @arc.loader
        def loader(client: arc.GatewayClient) -> None:
            client.add_plugin(plugin)
        """,
    )

    client = _client()
    client.load_extension(module)

    handle = HotReloadHandle(
        client,
        (tmp_path,),
        debounce=0.01,
        guild_id=None,
        sync_commands=False,
        restart_on_unknown=False,
        restart_argv=None,
    )

    _write(
        path,
        """
        from xuanqiao import arc

        plugin = arc.GatewayPlugin("test_plugin")

        @plugin.include
        @arc.slash_command("two", "Second version")
        async def two(ctx: arc.GatewayContext) -> None:
            await ctx.respond("two")

        @arc.loader
        def loader(client: arc.GatewayClient) -> None:
            client.add_plugin(plugin)
        """,
    )

    await handle._handle_changes({(1, str(path))})

    assert set(client._slash_commands) == {"two"}


@pytest.mark.asyncio
async def test_watcher_reloads_shared_helper_owners(module: str, tmp_path: Path) -> None:
    helper = tmp_path / f"{module}_helper.py"
    _write(helper, 'NAME = "one"\n')

    for suffix, plugin_name in (("a", "plugin_a"), ("b", "plugin_b")):
        _write(
            tmp_path / f"{module}_{suffix}.py",
            f"""
            from xuanqiao import arc

            import {helper.stem} as helper

            plugin = arc.GatewayPlugin("{plugin_name}")

            @plugin.include
            @arc.slash_command(f"{suffix}_{{helper.NAME}}", "Shared helper command")
            async def command(ctx: arc.GatewayContext) -> None:
                await ctx.respond(helper.NAME)

            @arc.loader
            def loader(client: arc.GatewayClient) -> None:
                client.add_plugin(plugin)
            """,
        )

    client = _client()
    client.load_extension(f"{module}_a")
    client.load_extension(f"{module}_b")

    assert set(client._slash_commands) == {"a_one", "b_one"}

    handle = HotReloadHandle(
        client,
        (tmp_path,),
        debounce=0.01,
        guild_id=None,
        sync_commands=False,
        restart_on_unknown=False,
        restart_argv=None,
    )

    _write(helper, 'NAME = "two"\n')
    await handle._handle_changes({(1, str(helper))})

    assert set(client._slash_commands) == {"a_two", "b_two"}


def test_unload_without_unloader(module: str, tmp_path: Path) -> None:
    path = tmp_path / f"{module}.py"
    _write(
        path,
        """
        from xuanqiao import arc

        plugin = arc.GatewayPlugin("test_plugin")

        @plugin.include
        @arc.slash_command("one", "First version")
        async def one(ctx: arc.GatewayContext) -> None:
            await ctx.respond("one")

        @arc.loader
        def loader(client: arc.GatewayClient) -> None:
            client.add_plugin(plugin)
        """,
    )

    client = _client()
    client.load_extension(module)
    client.unload_extension(module)

    assert client.plugins == {}
    assert client._slash_commands == {}
    assert client._loaded_extensions == []


def test_enable_hot_reload_registers_startup_hook(tmp_path: Path) -> None:
    pytest.importorskip("watchfiles")

    from xuanqiao.arc.dev import enable_hot_reload

    client = _client()
    handle = enable_hot_reload(client, paths=[tmp_path], sync_commands=False)

    assert client._startup_hooks
    handle.stop()


def test_enable_hot_reload_requires_existing_path(tmp_path: Path) -> None:
    pytest.importorskip("watchfiles")

    from xuanqiao.arc.dev import enable_hot_reload

    with pytest.raises(RuntimeError, match="does not exist"):
        enable_hot_reload(_client(), paths=[tmp_path / "missing"], sync_commands=False)


def _handle(
    client: MockClient,
    path: Path,
    *,
    restart_on_unknown: bool = False,
    restart_argv: t.Sequence[str] | None = None,
    load_new_extensions: bool = True,
    force_polling: bool = False,
) -> HotReloadHandle:
    return HotReloadHandle(
        client,
        (path,),
        debounce=0.01,
        guild_id=None,
        sync_commands=False,
        restart_on_unknown=restart_on_unknown,
        restart_argv=restart_argv,
        load_new_extensions=load_new_extensions,
        force_polling=force_polling,
    )


def _shared_extension_source(module: str, suffix: str, plugin_name: str) -> str:
    return f"""
    from xuanqiao import arc

    import {module}_helper as helper

    plugin = arc.GatewayPlugin("{plugin_name}")

    @plugin.include
    @arc.slash_command(f"{suffix}_{{helper.NAME}}", "Shared helper command")
    async def command(ctx: arc.GatewayContext) -> None:
        await ctx.respond(helper.NAME)

    @arc.loader
    def loader(client: arc.GatewayClient) -> None:
        client.add_plugin(plugin)
    """


def test_reload_extensions_imports_shared_helper_once(module: str, tmp_path: Path) -> None:
    _write(
        tmp_path / f"{module}_helper.py",
        """
        import pathlib

        with pathlib.Path("imports.log").open("a", encoding="utf-8") as log:
            log.write("x")

        NAME = "one"
        """,
    )

    for suffix, plugin_name in (("a", "plugin_a"), ("b", "plugin_b")):
        _write(tmp_path / f"{module}_{suffix}.py", _shared_extension_source(module, suffix, plugin_name))

    client = _client()
    client.load_extension(f"{module}_a")
    client.load_extension(f"{module}_b")

    assert set(client._slash_commands) == {"a_one", "b_one"}
    assert (tmp_path / "imports.log").read_text(encoding="utf-8") == "x"

    _write(
        tmp_path / f"{module}_helper.py",
        """
        import pathlib

        with pathlib.Path("imports.log").open("a", encoding="utf-8") as log:
            log.write("x")

        NAME = "two"
        """,
    )
    client.reload_extensions([f"{module}_a", f"{module}_b"], modules=[f"{module}_helper"])

    assert set(client._slash_commands) == {"a_two", "b_two"}
    assert (tmp_path / "imports.log").read_text(encoding="utf-8") == "xx"


@pytest.mark.asyncio
async def test_watcher_unloads_deleted_extension(module: str, tmp_path: Path) -> None:
    path = tmp_path / f"{module}.py"
    _write(
        path,
        """
        from xuanqiao import arc

        plugin = arc.GatewayPlugin("test_plugin")

        @plugin.include
        @arc.slash_command("one", "First version")
        async def one(ctx: arc.GatewayContext) -> None:
            await ctx.respond("one")

        @arc.loader
        def loader(client: arc.GatewayClient) -> None:
            client.add_plugin(plugin)
        """,
    )

    client = _client()
    client.load_extension(module)
    handle = _handle(client, tmp_path)

    path.unlink()
    await handle._handle_changes({(3, str(path))})

    assert client._loaded_extensions == []
    assert client.plugins == {}
    assert client._slash_commands == {}
    assert module not in sys.modules


@pytest.mark.asyncio
async def test_watcher_loads_new_extension(module: str, tmp_path: Path) -> None:
    client = _client()
    handle = _handle(client, tmp_path)

    path = tmp_path / f"{module}.py"
    _write(
        path,
        """
        from xuanqiao import arc

        plugin = arc.GatewayPlugin("test_plugin")

        @plugin.include
        @arc.slash_command("one", "First version")
        async def one(ctx: arc.GatewayContext) -> None:
            await ctx.respond("one")

        @arc.loader
        def loader(client: arc.GatewayClient) -> None:
            client.add_plugin(plugin)
        """,
    )

    await handle._handle_changes({(1, str(path))})

    assert client._loaded_extensions == [module]
    assert set(client._slash_commands) == {"one"}


@pytest.mark.asyncio
async def test_watcher_does_not_load_new_extensions_when_disabled(module: str, tmp_path: Path) -> None:
    client = _client()
    handle = _handle(client, tmp_path, load_new_extensions=False)

    path = tmp_path / f"{module}.py"
    _write(
        path,
        """
        from xuanqiao import arc

        @arc.loader
        def loader(client: arc.GatewayClient) -> None:
            pass
        """,
    )

    await handle._handle_changes({(1, str(path))})

    assert client._loaded_extensions == []


@pytest.mark.asyncio
async def test_watcher_ignores_new_file_without_loader(module: str, tmp_path: Path) -> None:
    client = _client()
    handle = _handle(client, tmp_path)

    path = tmp_path / f"{module}_helper.py"
    _write(path, "VALUE = 1\n")

    await handle._handle_changes({(1, str(path))})

    assert client._loaded_extensions == []


@pytest.mark.asyncio
async def test_watcher_restarts_on_unknown_change(
    module: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[tuple[str, list[str]]] = []
    monkeypatch.setattr("xuanqiao.arc.dev.os.execv", lambda file, argv: calls.append((file, argv)))

    client = _client()
    restart_argv = ["python", "-m", "xuanqiao", "dev", "bot.py"]
    handle = _handle(client, tmp_path, restart_on_unknown=True, restart_argv=restart_argv)

    path = tmp_path / f"{module}_config.py"
    _write(path, "VALUE = 1\n")

    await handle._handle_changes({(2, str(path))})
    await asyncio.sleep(0)

    assert calls == [(restart_argv[0], restart_argv)]
