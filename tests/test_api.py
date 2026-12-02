from datetime import UTC, datetime, timedelta
from email.utils import format_datetime

import pytest
from aiohttp import ClientConnectionError
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from custom_components.purpleair.api import (
    URL,
    InvalidAuth,
    PurpleAirError,
    RateLimited,
    StationNotFound,
    fetch_station,
)


@pytest.mark.parametrize(
    ("status", "body", "kind"),
    [
        (401, {}, InvalidAuth),
        (403, {}, InvalidAuth),
        (400, {"error": "InvalidDataReadKeyError"}, InvalidAuth),
        (402, {}, PurpleAirError),
        (404, {}, StationNotFound),
        (503, {}, PurpleAirError),
        (429, {}, RateLimited),
        (302, {}, PurpleAirError),
        (200, [], PurpleAirError),
        (200, {"sensor": {"sensor_index": 43}}, PurpleAirError),
    ],
)
async def test_safe_errors(hass, aioclient_mock, caplog, status, body, kind):
    api_key, station_key = "sentinel-api", "sentinel-private"
    caplog.set_level("DEBUG", logger="custom_components.purpleair")
    aioclient_mock.get(f"{URL}/42", status=status, json=body)
    with pytest.raises(kind) as caught:
        await fetch_station(
            async_get_clientsession(hass), "42", api_key, station_key, ("last_seen",)
        )
    for secret in (api_key, station_key):
        assert secret not in str(caught.value)
        assert secret not in caplog.text


async def test_transport_error_has_no_request_url(hass, aioclient_mock):
    aioclient_mock.get(
        f"{URL}/42", exc=ClientConnectionError("query with sentinel-private")
    )
    with pytest.raises(PurpleAirError) as caught:
        await fetch_station(
            async_get_clientsession(hass), "42", "fixture", None, ("name",)
        )
    assert caught.value.__suppress_context__
    assert "sentinel-private" not in str(caught.value)


def test_retry_after():
    assert RateLimited("600").delay == 600
    assert RateLimited("invalid").delay is None
    assert RateLimited(None).delay is None
    future = datetime.now(UTC) + timedelta(minutes=10)
    assert 598 <= RateLimited(format_datetime(future)).delay <= 600
