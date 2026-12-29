"""
The year-wide games, lines and weather fetches pass timeout=30 to httpx.

These pull a whole season from CFBD, which can take longer than httpx's
5-second default. Without an explicit timeout a slow fetch raised and the
route answered with a 500. The other CFBD calls already use 30 seconds.

httpx is stubbed out, so this runs with no API key and no network, and the
service's cache points at a temp file so the repo's cache.json is untouched.
"""
import asyncio
from unittest.mock import AsyncMock, MagicMock

import httpx
import pytest

from services.cfbd_service import CFBDService

YEAR_WIDE_FETCHES = [
    ("fetch_games_for_year", "/games"),
    ("fetch_lines_for_year", "/lines"),
    ("fetch_weather_for_year", "/games/weather"),
]


@pytest.mark.parametrize("method_name, path", YEAR_WIDE_FETCHES)
def test_year_wide_fetch_uses_30_second_timeout(method_name, path, tmp_path, monkeypatch):
    service = CFBDService.__new__(CFBDService)
    service.cache_file = tmp_path / "cache.json"
    service._cache = {}

    response = MagicMock()
    response.raise_for_status.return_value = None
    response.json.return_value = [{"id": 1}]
    get = AsyncMock(return_value=response)
    monkeypatch.setattr(httpx.AsyncClient, "get", get)

    data = asyncio.run(getattr(service, method_name)(2025))

    assert data == [{"id": 1}]
    get.assert_awaited_once()
    url = get.await_args.args[0]
    assert url.endswith(path)
    assert get.await_args.kwargs.get("timeout") == 30
