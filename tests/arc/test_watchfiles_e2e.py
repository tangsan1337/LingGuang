from __future__ import annotations

import importlib.util
import subprocess
import sys
import textwrap
import time
import typing as t
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(
    importlib.util.find_spec("watchfiles") is None,
    reason='watchfiles is not installed; install "xuanqiao[dev]"',
)

_MAIN = """
import asyncio

import xuanqiao
from xuanqiao import arc


def main() -> None:
    client = arc.RESTClient(xuanqiao.RESTBot("token"))
    client.load_extensions_from("extensions")

    handle = arc.dev.enable_hot_reload(
        client,
        paths=["extensions"],
        debounce=0.05,
        sync_commands=False,
    )

    async def run() -> None:
        handle.start()
        await asyncio.sleep(120)

    asyncio.run(run())


if __name__ == "__main__":
    main()
"""

_PROBE = """
import pathlib

from xuanqiao import arc

VERSION = {version}

plugin = arc.RESTPlugin("probe")


@plugin.include
@arc.slash_command("probe", "Probe")
async def probe(ctx: arc.RESTContext) -> None:
    ...


@arc.loader
def loader(client: arc.RESTClient) -> None:
    client.add_plugin(plugin)
    pathlib.Path("loaded.txt").write_text(str(VERSION), encoding="utf-8")
"""

_EXTRA = """
import pathlib

from xuanqiao import arc

plugin = arc.RESTPlugin("extra")


@plugin.include
@arc.slash_command("extra", "Extra")
async def extra(ctx: arc.RESTContext) -> None:
    ...


@arc.loader
def loader(client: arc.RESTClient) -> None:
    client.add_plugin(plugin)
    pathlib.Path("extra.txt").write_text("loaded", encoding="utf-8")
"""


def _write(path: Path, source: str) -> None:
    path.write_text(textwrap.dedent(source), encoding="utf-8")


def _wait_for(process: subprocess.Popen[t.Any], path: Path, expected: str, timeout: float = 30.0) -> None:
    deadline = time.monotonic() + timeout

    while time.monotonic() < deadline:
        if path.exists():
            try:
                if path.read_text(encoding="utf-8") == expected:
                    return
            except OSError:
                pass

        if process.poll() is not None:
            break

        time.sleep(0.05)

    raise AssertionError(f"timed out waiting for '{path.name}' to become {expected!r}")


def test_watcher_reloads_and_loads_new_extensions(tmp_path: Path) -> None:
    extensions = tmp_path / "extensions"
    extensions.mkdir()

    (tmp_path / "main.py").write_text(_MAIN, encoding="utf-8")
    _write(extensions / "probe.py", _PROBE.format(version=1))

    log_path = tmp_path / "child.log"
    log = log_path.open("w", encoding="utf-8")

    process = subprocess.Popen(
        [sys.executable, "main.py"],
        cwd=tmp_path,
        stdout=log,
        stderr=subprocess.STDOUT,
        text=True,
    )

    failure: AssertionError | None = None

    try:
        _wait_for(process, tmp_path / "loaded.txt", "1")

        # Give watchfiles a moment to install the watch before touching the source.
        time.sleep(0.5)

        _write(extensions / "probe.py", _PROBE.format(version=2))
        _wait_for(process, tmp_path / "loaded.txt", "2")

        _write(extensions / "extra.py", _EXTRA)
        _wait_for(process, tmp_path / "extra.txt", "loaded")
    except AssertionError as exc:
        failure = exc
    finally:
        process.kill()
        process.communicate(timeout=10)
        log.close()

    if failure is not None:
        output = log_path.read_text(encoding="utf-8", errors="replace")
        pytest.fail(f"{failure}\n--- child output ---\n{output}")
