"""PurpleAir station sensors."""

from homeassistant.components.sensor import SensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from . import PurpleAirEntry
from .const import DOMAIN, MAX_AGE
from .coordinator import PurpleAirCoordinator
from .sensor_descriptions import (
    AQI_DESCRIPTION,
    SIMPLE_SENSOR_DESCRIPTIONS,
    PASensorDescription,
)

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: PurpleAirEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities(
        PurpleAirSensor(entry.runtime_data, description)
        for description in (AQI_DESCRIPTION, *SIMPLE_SENSOR_DESCRIPTIONS)
    )


class PurpleAirSensor(CoordinatorEntity[PurpleAirCoordinator], SensorEntity):
    """Expose a station reading under its original registry identifier."""

    _attr_has_entity_name = True
    _attr_attribution = "Data provided by PurpleAir"
    entity_description: PASensorDescription

    def __init__(
        self, coordinator: PurpleAirCoordinator, description: PASensorDescription
    ) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{coordinator.station_id}_{description.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, coordinator.station_id)}
        )

    @property
    def available(self) -> bool:
        seen = self.coordinator.data.get("last_seen")
        return bool(
            super().available
            and seen
            and dt_util.utcnow() - seen <= MAX_AGE
            and self.native_value is not None
        )

    @property
    def native_value(self) -> float | int | None:
        return self.coordinator.data[self.entity_description.attr_name]

    @property
    def extra_state_attributes(self) -> dict | None:
        if self.entity_description.key != "air_quality_index":
            return None
        data = self.coordinator.data
        confidence = data["confidence"]
        if confidence is not None and not 0 <= confidence <= 100:
            confidence = None
        return {
            "confidence": confidence,
            "low_confidence": confidence < 90 if confidence is not None else None,
            "last_seen": dt_util.as_local(data["last_seen"])
            if data["last_seen"]
            else None,
            "adc": data["analog_input"],
            "rssi": data["rssi"],
            "uptime": data["uptime"],
            "status": data["status"],
        }
