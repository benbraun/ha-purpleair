"""Poll the station using the credentials belonging to its config entry."""

import logging
from datetime import UTC, datetime, timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import (
    DEVICE_FIELDS,
    READING_FIELDS,
    InvalidAuth,
    PurpleAirError,
    RateLimited,
    fetch_station,
)
from .aqi import RollingHour, aqi, number
from .const import DOMAIN, MAX_AGE, POLL_INTERVAL


class PurpleAirCoordinator(DataUpdateCoordinator[dict]):
    """Share one poll across a station's entities."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        super().__init__(
            hass,
            logging.getLogger(__name__),
            config_entry=entry,
            name=DOMAIN,
            update_interval=POLL_INTERVAL,
        )
        self.station_id = str(entry.data["pa_sensor_id"])
        self.history = RollingHour()
        self.metadata_due: datetime | None = None

    async def _async_update_data(self) -> dict:
        entry = self.config_entry
        assert entry is not None
        now = dt_util.utcnow()
        refresh_device = self.metadata_due is None or self.metadata_due <= now
        fields = READING_FIELDS + DEVICE_FIELDS if refresh_device else READING_FIELDS
        try:
            station = await fetch_station(
                async_get_clientsession(self.hass),
                self.station_id,
                entry.data["api_key"],
                entry.data.get("key"),
                fields,
            )
        except InvalidAuth as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except RateLimited as err:
            raise UpdateFailed(
                str(err), retry_after=max(POLL_INTERVAL.total_seconds(), err.delay or 0)
            ) from err
        except PurpleAirError as err:
            raise UpdateFailed(str(err)) from err

        values = {field: number(station.get(field)) for field in READING_FIELDS}
        epoch = values.pop("last_seen")
        seen = None
        if epoch is not None and 0 < epoch <= now.timestamp() + 60:
            seen = datetime.fromtimestamp(epoch, UTC)
        if (
            seen
            and self.data
            and (previous := self.data.get("last_seen"))
            and seen < previous
        ):
            raise UpdateFailed("PurpleAir returned an older observation")

        data = {
            **values,
            "last_seen": seen,
            "raw_aqi": None,
            "corrected_aqi": None,
            "status": None,
        }
        for field in ("pm1.0_atm", "pm2.5_atm", "pm10.0_atm", "pm2.5_cf_1"):
            if data[field] is not None and data[field] < 0:
                data[field] = None
        if (pm := data["pm2.5_atm"]) is not None:
            data["raw_aqi"] = aqi(pm)
        rh = data["humidity"]
        if rh is not None and 0 <= rh <= 100:
            data["humidity"] = min(100, rh + 4)
            if (
                seen
                and now - seen <= MAX_AGE
                and (cf1 := data["pm2.5_cf_1"]) is not None
            ):
                data["corrected_aqi"], data["status"] = self.history.update(
                    seen, cf1, rh
                )
        else:
            data["humidity"] = None
        if data["temperature"] is not None:
            data["temperature"] -= 8
        if refresh_device:
            model = " ".join(
                str(station[key]) for key in ("model", "hardware") if station.get(key)
            )
            metadata = {}
            if model:
                metadata["model"] = model
            if firmware := station.get("firmware_version"):
                metadata["sw_version"] = str(firmware)
            dr.async_get(self.hass).async_get_or_create(
                config_entry_id=entry.entry_id,
                identifiers={(DOMAIN, self.station_id)},
                manufacturer="PurpleAir",
                name=entry.title,
                **metadata,
            )
            self.metadata_due = now + timedelta(days=1)
        return data
