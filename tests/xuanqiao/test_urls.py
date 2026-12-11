from __future__ import annotations

from xuanqiao import urls


def test_gateway_and_rest_version_is_ten() -> None:
    assert urls.VERSION == 10


def test_rest_url_uses_the_api_version() -> None:
    assert urls.REST_API_URL == f"{urls.BASE_URL}/api/v10"
    assert urls.REST_API_URL.endswith("/api/v10")
