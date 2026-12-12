# Copyright (c) 2020 Nekokatt
# Copyright (c) 2021-present davfsa
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.
"""Provides the `python -m xuanqiao` and `xuanqiao` commands to the shell."""

from __future__ import annotations

import argparse
import functools
import pathlib
import platform
import runpy
import sys
import typing as t

from xuanqiao import _about
from xuanqiao.arc.abc.client import Client
from xuanqiao.arc.dev import enable_hot_reload


def _print_info() -> None:
    path = str(pathlib.Path(_about.__file__).resolve().parent)
    sha1 = _about.__git_sha1__[:8]
    version = _about.__version__
    py_impl = platform.python_implementation()
    py_ver = platform.python_version()
    py_compiler = platform.python_compiler()

    sys.stderr.write(f"xuanqiao ({version}) [{sha1}]\n")
    sys.stderr.write(f"located at {path}\n")
    sys.stderr.write(f"author: {_about.__author__} <{_about.__email__}>\n")
    sys.stderr.write(f"github: {_about.__url__}\n")
    sys.stderr.write(f"telegram: {_about.__telegram__}\n")
    sys.stderr.write(f"{py_impl} {py_ver} {py_compiler}\n")
    sys.stderr.write(" ".join(frag.strip() for frag in platform.uname() if frag and frag.strip()) + "\n")


def _install_hot_reload(
    *,
    paths: t.Sequence[str],
    guild_id: int | None,
    debounce: float,
    sync_commands: bool,
    restart_on_unknown: bool,
    load_new_extensions: bool,
    force_polling: bool,
    restart_argv: t.Sequence[str],
) -> None:
    original: t.Callable[..., None] = t.cast("t.Callable[..., None]", t.cast("t.Any", Client).__init__)
    enabled = False

    @functools.wraps(original)
    def patched_init(self: t.Any, *args: t.Any, **kwargs: t.Any) -> None:  # noqa: ANN401
        nonlocal enabled

        original(self, *args, **kwargs)

        if enabled:
            return

        enabled = True
        enable_hot_reload(
            self,
            paths=paths,
            guild_id=guild_id,
            debounce=debounce,
            sync_commands=sync_commands,
            restart_on_unknown=restart_on_unknown,
            restart_argv=restart_argv,
            load_new_extensions=load_new_extensions,
            force_polling=force_polling,
        )

    t.cast("t.Any", Client).__init__ = patched_init


def _run_dev(args: argparse.Namespace) -> None:
    app = pathlib.Path(args.app).resolve()

    if not app.is_file():
        sys.stderr.write(f"error: application file '{args.app}' does not exist\n")
        raise SystemExit(2)

    paths = tuple(args.extensions) or (str(app.parent),)
    restart_argv = [sys.executable, "-m", "xuanqiao", *sys.argv[1:]]

    _install_hot_reload(
        paths=paths,
        guild_id=args.guild_id,
        debounce=args.debounce,
        sync_commands=not args.no_sync,
        restart_on_unknown=not args.no_restart,
        load_new_extensions=not args.no_new_extensions,
        force_polling=args.poll,
        restart_argv=restart_argv,
    )

    sys.path.insert(0, str(app.parent))
    sys.argv = [str(app)]
    runpy.run_path(str(app), run_name="__main__")


def main() -> None:
    """Run the XuanQiao command line interface."""
    parser = argparse.ArgumentParser(prog="xuanqiao", description="XuanQiao (玄桥) command line interface.")
    subcommands = parser.add_subparsers(dest="command")

    subcommands.add_parser("info", help="Print package information.")
    dev = subcommands.add_parser("dev", help="Run a bot with hot reloading of Arc extensions.")
    dev.add_argument("app", help="Path to the bot's entry point (for example `bot.py`).")
    dev.add_argument(
        "--extensions",
        action="append",
        default=[],
        metavar="DIR",
        help="Directory to watch for extension changes. Can be passed multiple times.",
    )
    dev.add_argument(
        "--guild-id",
        type=int,
        default=None,
        help="Sync commands to this guild after a reload. Guild commands update instantly.",
    )
    dev.add_argument(
        "--debounce",
        type=float,
        default=0.3,
        metavar="SECONDS",
        help="How long to wait for additional file changes before reloading (default: 0.3).",
    )
    dev.add_argument("--no-sync", action="store_true", help="Do not sync commands after a reload.")
    dev.add_argument(
        "--no-restart",
        action="store_true",
        help="Do not restart the process when a file outside of a loaded extension changes.",
    )
    dev.add_argument("--no-new-extensions", action="store_true", help="Do not automatically load new extension files.")
    dev.add_argument(
        "--poll", action="store_true", help="Poll the filesystem instead of relying on OS change notifications."
    )

    args = parser.parse_args()

    if args.command == "dev":
        _run_dev(args)
        return

    _print_info()
