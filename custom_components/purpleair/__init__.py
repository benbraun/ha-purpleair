"""Set up PurpleAir stations and migrate upstream config entries in place."""

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers import entity_registry as er

from .const import DOMAIN
from .coordinator import PurpleAirCoordinator

type PurpleAirEntry = ConfigEntry[PurpleAirCoordinator]
PLATFORMS = [Platform.SENSOR]


async def async_migrate_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Normalize the station index without touching registry identifiers."""
    if entry.version > 4:
        return False
    if entry.version < 4:
        data = dict(entry.data)
        if entry.version == 1:
            data["pa_sensor_id"] = data.pop("id")
        elif entry.version == 2:
            data["pa_sensor_id"] = data.pop("node_id")
        data.update(pa_sensor_id=str(data["pa_sensor_id"]), api_key="", api_version=0)
        hass.config_entries.async_update_entry(entry, data=data, version=4)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: PurpleAirEntry) -> bool:
    """Fetch one observation before adding the entities."""
    if entry.data.get("api_version") == 0 or not entry.data.get("api_key"):
        raise ConfigEntryAuthFailed("A PurpleAir API read key is required")
    coordinator = PurpleAirCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    registry = er.async_get(hass)
    if obsolete := registry.async_get_entity_id(
        "air_quality", DOMAIN, f"{entry.unique_id}_air_quality"
    ):
        registry.async_remove(obsolete)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: PurpleAirEntry) -> bool:
    """Unload the station and release its coordinator listeners."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
