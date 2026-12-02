"""Defines sensor entity descriptions for v1 sensors."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import (
    PERCENTAGE,
    UnitOfDensity,
    UnitOfPressure,
    UnitOfTemperature,
)


@dataclass(frozen=True, kw_only=True)
class PASensorDescription(SensorEntityDescription):
    """Extra properties."""

    attr_name: str


AQI_DESCRIPTION = PASensorDescription(
    key="air_quality_index",
    translation_key="air_quality_index",
    icon="mdi:weather-hazy",
    device_class=SensorDeviceClass.AQI,
    state_class=SensorStateClass.MEASUREMENT,
    native_unit_of_measurement=None,
    attr_name="corrected_aqi",
    entity_registry_enabled_default=True,
)

SIMPLE_SENSOR_DESCRIPTIONS: Final = [
    PASensorDescription(
        key="aqi_raw",
        translation_key="aqi_raw",
        icon="mdi:weather-hazy",
        device_class=SensorDeviceClass.AQI,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=None,
        entity_registry_enabled_default=False,
        attr_name="raw_aqi",
    ),
    PASensorDescription(
        key="pm25",
        translation_key="pm25",
        icon="mdi:blur",
        device_class=SensorDeviceClass.PM25,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfDensity.MICROGRAMS_PER_CUBIC_METER,
        entity_registry_enabled_default=False,
        attr_name="pm2.5_atm",
    ),
    PASensorDescription(
        key="pm1",
        translation_key="pm1",
        icon="mdi:blur",
        device_class=SensorDeviceClass.PM1,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfDensity.MICROGRAMS_PER_CUBIC_METER,
        entity_registry_enabled_default=False,
        attr_name="pm1.0_atm",
    ),
    PASensorDescription(
        key="pm10",
        translation_key="pm10",
        icon="mdi:blur",
        device_class=SensorDeviceClass.PM10,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfDensity.MICROGRAMS_PER_CUBIC_METER,
        entity_registry_enabled_default=False,
        attr_name="pm10.0_atm",
    ),
    PASensorDescription(
        key="humidity",
        translation_key="humidity",
        icon="mdi:water-percent",
        device_class=SensorDeviceClass.HUMIDITY,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=PERCENTAGE,
        entity_registry_enabled_default=False,
        attr_name="humidity",
    ),
    PASensorDescription(
        key="temp",
        translation_key="temp",
        icon="mdi:thermometer",
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTemperature.FAHRENHEIT,
        entity_registry_enabled_default=False,
        attr_name="temperature",
    ),
    PASensorDescription(
        key="pressure",
        translation_key="pressure",
        icon="mdi:gauge",
        device_class=SensorDeviceClass.PRESSURE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfPressure.HPA,
        entity_registry_enabled_default=False,
        attr_name="pressure",
    ),
]
