from __future__ import annotations

import struct

import xuanqiao as xq
import pytest

apitest = pytest.importorskip("testbot.apitest")


def test_report_counts_and_renders_categories() -> None:
    report = apitest.TestReport()
    report.add("REST", "GET /gateway", apitest.Status.PASS)
    report.add("REST", "GET /users/@me", apitest.Status.PASS, "bot")
    report.add("Guild", "GET /guilds/{guild}", apitest.Status.SKIP, "Forbidden")
    report.add("Guild", "PATCH /guilds/{guild}", apitest.Status.FAIL, "BadRequest")
    report.finish()

    assert report.passed == 2
    assert report.skipped == 1
    assert report.failed == 1
    assert report.duration >= 0

    chunks = report.render()
    assert len(chunks) == 1
    rendered = chunks[0]
    assert "2 passed, 1 skipped, 1 failed" in rendered
    assert "**REST**" in rendered
    assert "**Guild**" in rendered
    assert "✅ GET /users/@me — bot" in rendered


def test_chunk_lines_splits_and_truncates() -> None:
    chunks = apitest._chunk_lines(["a" * 30, "b" * 30, "c" * 100], 50)

    assert all(len(chunk) <= 50 for chunk in chunks)
    assert chunks[0] == "a" * 30
    assert chunks[1] == "b" * 30
    assert chunks[2].endswith("...")


def test_short_error_is_single_line_and_bounded() -> None:
    rendered = apitest._short_error(ValueError("first line\nsecond line" + "x" * 500))

    assert "\n" not in rendered
    assert rendered.startswith("ValueError: first line second line")
    assert len(rendered) <= apitest._DETAIL_LIMIT


def test_png_bytes_has_valid_signature_and_size() -> None:
    data = apitest.png_bytes(width=8, height=4)

    assert data.startswith(b"\x89PNG\r\n\x1a\n")
    assert data.endswith(b"IEND\xaeB`\x82")
    width, height = struct.unpack(">II", data[16:24])
    assert (width, height) == (8, 4)


def _runner() -> apitest.ApiTestRunner:
    runner = apitest.ApiTestRunner.__new__(apitest.ApiTestRunner)
    runner.report = apitest.TestReport()
    return runner


@pytest.mark.asyncio
async def test_check_records_sync_async_and_skips() -> None:
    runner = _runner()

    assert await runner._check("Test", "sync", lambda: "ok")
    assert runner.report.results[-1].status is apitest.Status.PASS
    assert runner.report.results[-1].detail == "ok"

    async def async_value() -> str:
        return "async"

    assert await runner._check("Test", "async", async_value)
    assert runner.report.results[-1].detail == "async"

    async def forbidden() -> None:
        raise xq.ForbiddenError("https://discord.com/api", {}, b"", "missing permission")

    assert not await runner._check("Test", "forbidden", forbidden)
    assert runner.report.results[-1].status is apitest.Status.SKIP

    def optional_failure() -> None:
        raise ValueError("not available")

    assert not await runner._check("Test", "optional", optional_failure, optional=True)
    assert runner.report.results[-1].status is apitest.Status.SKIP

    assert not await runner._check("Test", "required", optional_failure)
    assert runner.report.results[-1].status is apitest.Status.FAIL
