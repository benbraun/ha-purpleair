"""Configure a station or replace its credentials without recreating its entry."""

import probatio
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_API_KEY, CONF_ID
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .api import (
    InvalidAuth,
    PurpleAirError,
    RateLimited,
    StationNotFound,
    fetch_station,
)
from .const import DOMAIN

READ_KEY = "sensor_read_key"
PASSWORD = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))


class PurpleAirConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 4

    async def async_step_user(self, user_input: dict | None = None) -> ConfigFlowResult:
        return await self._station_form("user", user_input)

    async def async_step_reauth(self, entry_data: dict) -> ConfigFlowResult:
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict | None = None
    ) -> ConfigFlowResult:
        return await self._station_form("reauth_confirm", user_input)

    async def async_step_reconfigure(
        self, user_input: dict | None = None
    ) -> ConfigFlowResult:
        return await self._station_form("reconfigure", user_input)

    async def _station_form(
        self, step: str, user_input: dict | None
    ) -> ConfigFlowResult:
        entry = None
        if step == "reauth_confirm":
            entry = self._get_reauth_entry()
        elif step == "reconfigure":
            entry = self._get_reconfigure_entry()

        # Preserve the original convenience of adding stations with a saved key.
        # A supplied replacement always takes precedence, without displaying a saved key.
        if entry:
            saved = entry.data.get(CONF_API_KEY)
        else:
            keys = {
                item.data[CONF_API_KEY]
                for item in self._async_current_entries()
                if item.data.get(CONF_API_KEY)
            }
            saved = keys.pop() if len(keys) == 1 else None
        errors = {}
        if user_input is not None:
            station_id = str(
                entry.data["pa_sensor_id"] if entry else user_input[CONF_ID]
            ).strip()
            api_key = (user_input.get(CONF_API_KEY) or saved or "").strip()
            read_key = (
                user_input.get(READ_KEY) or (entry and entry.data.get("key")) or ""
            ).strip()
            if (
                not station_id.isascii()
                or not station_id.isdecimal()
                or not station_id.strip("0")
            ):
                errors["base"] = "invalid_station"
            elif not api_key:
                errors["base"] = "invalid_auth"
            else:
                station_id = station_id.lstrip("0")
                if entry is None:
                    await self.async_set_unique_id(f"purpleair_{station_id}")
                    self._abort_if_unique_id_configured()
                try:
                    station = await fetch_station(
                        async_get_clientsession(self.hass),
                        station_id,
                        api_key,
                        read_key,
                        ("name", "private"),
                    )
                except InvalidAuth:
                    errors["base"] = "invalid_auth"
                except StationNotFound:
                    errors["base"] = "station_not_found"
                except RateLimited:
                    errors["base"] = "rate_limited"
                except PurpleAirError:
                    errors["base"] = "cannot_connect"
                else:
                    title = str(station.get("name") or station_id)
                    private = station.get("private") in (1, "1", True)
                    data = {
                        "pa_sensor_id": station_id,
                        "title": title,
                        "api_version": 1,
                        CONF_API_KEY: api_key,
                        "hidden": private,
                        "key": read_key or None,
                    }
                    if entry:
                        return self.async_update_reload_and_abort(
                            entry, data_updates=data
                        )
                    return self.async_create_entry(title=title, data=data)

        fields = {}
        if entry is None:
            fields[probatio.Required(CONF_ID)] = str
        api_field = (
            probatio.Optional
            if saved and step != "reauth_confirm"
            else probatio.Required
        )
        fields[api_field(CONF_API_KEY)] = PASSWORD
        fields[probatio.Optional(READ_KEY)] = PASSWORD
        return self.async_show_form(
            step_id=step,
            data_schema=probatio.Schema(fields),
            errors=errors,
            description_placeholders={"station": entry.title} if entry else None,
        )
