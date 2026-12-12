from __future__ import annotations

import sys
import typing as t
from pathlib import Path

import pytest

from xuanqiao import cli


def _run_dev(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, *argv: str) -> dict[str, t.Any]:
    app = tmp_path / "bot.py"
    app.write_text("", encoding="utf-8")

    captured: dict[str, t.Any] = {}

    def fake_install(**kwargs: t.Any) -> None:
        captured["install"] = kwargs

    def fake_run(path: str, *, run_name: str) -> None:
        captured["run"] = (path, run_name)

    monkeypatch.setattr(cli, "_install_hot_reload", fake_install)
    monkeypatch.setattr(cli.runpy, "run_path", fake_run)
    monkeypatch.setattr(sys, "path", list(sys.path))
    monkeypatch.setattr(sys, "argv", ["xuanqiao", "dev", str(app), *argv])

    cli.main()
    return captured


def test_dev_uses_defaults(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    captured = _run_dev(monkeypatch, tmp_path)
    install = captured["install"]

    assert install["paths"] == (str(tmp_path.resolve()),)
    assert install["guild_id"] is None
    assert install["debounce"] == 0.3
    assert install["sync_commands"] is True
    assert install["restart_on_unknown"] is True
    assert install["load_new_extensions"] is True
    assert install["force_polling"] is False
    assert captured["run"] == (str(tmp_path.resolve() / "bot.py"), "__main__")


def test_dev_passes_flags_to_hot_reload(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    captured = _run_dev(
        monkeypatch,
        tmp_path,
        "--extensions",
        "ext",
        "--guild-id",
        "42",
        "--debounce",
        "1.5",
        "--no-sync",
        "--no-restart",
        "--no-new-extensions",
        "--poll",
    )
    install = captured["install"]

    assert install["paths"] == ("ext",)
    assert install["guild_id"] == 42
    assert install["debounce"] == 1.5
    assert install["sync_commands"] is False
    assert install["restart_on_unknown"] is False
    assert install["load_new_extensions"] is False
    assert install["force_polling"] is True
    assert install["restart_argv"][:3] == [sys.executable, "-m", "xuanqiao"]


def test_dev_rejects_missing_entry_point(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(sys, "argv", ["xuanqiao", "dev", str(tmp_path / "missing.py")])

    with pytest.raises(SystemExit) as exc_info:
        cli.main()

    assert exc_info.value.code == 2
