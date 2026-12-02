"""Read one station from PurpleAir's v1 API."""

from datetime import UTC, datetime
from email.utils import parsedate_to_datetime

from aiohttp import ClientError, ClientSession, ClientTimeout

URL = "https://api.purpleair.com/v1/sensors"
READING_FIELDS = (
    "last_seen",
    "confidence",
    "humidity",
    "temperature",
    "pressure",
    "analog_input",
    "rssi",
    "uptime",
    "pm1.0_atm",
    "pm2.5_atm",
    "pm10.0_atm",
    "pm2.5_cf_1",
)
DEVICE_FIELDS = ("model", "hardware", "firmware_version")


class PurpleAirError(Exception):
    """A safe, user-facing failure message."""


class InvalidAuth(PurpleAirError):
    """The supplied API or station read key is invalid."""


class StationNotFound(PurpleAirError):
    """The station was not found or is private."""


class RateLimited(PurpleAirError):
    """The service has requested a delay before polling again."""

    def __init__(self, retry_after: str | None) -> None:
        super().__init__("PurpleAir rate limit reached")
        self.delay = None
        if retry_after:
            try:
                if retry_after.isascii() and retry_after.isdecimal():
                    self.delay = int(retry_after)
                else:
                    date = parsedate_to_datetime(retry_after)
                    self.delay = max(0, (date - datetime.now(UTC)).total_seconds())
            except ValueError, TypeError, OverflowError:
                pass


async def fetch_station(
    session: ClientSession,
    station_id: str,
    api_key: str,
    read_key: str | None,
    fields: tuple[str, ...],
) -> dict:
    """Return the requested station. Never propagate a URL, headers or server body."""
    if not station_id.isascii() or not station_id.isdecimal():
        raise StationNotFound("Invalid PurpleAir station index")
    params = {"fields": ",".join(fields)}
    if read_key:
        params["read_key"] = read_key
    try:
        async with session.get(
            f"{URL}/{station_id}",
            headers={"X-API-Key": api_key},
            params=params,
            timeout=ClientTimeout(total=20),
            allow_redirects=False,
        ) as response:
            status = response.status
            if status in (401, 403):
                raise InvalidAuth("PurpleAir rejected the credentials")
            if status == 404:
                raise StationNotFound("PurpleAir station not found or private")
            if status == 429:
                raise RateLimited(response.headers.get("Retry-After"))
            if status == 402:
                raise PurpleAirError(
                    "PurpleAir API points or billing require attention"
                )
            if status == 400:
                error = await response.json()
                if isinstance(error, dict) and error.get("error") in (
                    "InvalidDataReadKeyError",
                    "ApiKeyInvalidError",
                    "ApiKeyTypeError",
                    "ApiKeyMissingError",
                ):
                    raise InvalidAuth("PurpleAir rejected the credentials")
            if status != 200:
                raise PurpleAirError(f"PurpleAir returned HTTP {status}")
            data = await response.json()
    except ClientError, TimeoutError, ValueError, UnicodeError:
        raise PurpleAirError("Could not read the PurpleAir response") from None
    station = data.get("sensor") if isinstance(data, dict) else None
    if not isinstance(station, dict) or str(station.get("sensor_index")) != station_id:
        raise PurpleAirError("PurpleAir returned an unexpected station")
    return station
