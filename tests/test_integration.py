from datetime import timedelta

import probatio
import pytest
from homeassistant import config_entries
from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import MockConfigEntry

from custom_components.purpleair.api import URL
from custom_components.purpleair.const import DOMAIN

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")


def entry(hass, station="42", **kwargs):
    item = MockConfigEntry(
        domain=DOMAIN,
        title="Test Station",
        unique_id=f"purpleair_{station}",
        version=4,
        data={
            "pa_sensor_id": station,
            "api_version": 1,
            "api_key": "fixture-api-" + station,
            "title": "Test Station",
            "hidden": False,
            "key": None,
            **kwargs,
        },
    )
    item.add_to_hass(hass)
    return item


def respond(mock, station="42", **values):
    mock.get(
        f"{URL}/{station}",
        json={
            "sensor": {
                "sensor_index": int(station),
                "name": "Test Station",
                "last_seen": int(dt_util.utcnow().timestamp()),
                "pm2.5_atm": 9,
                "pm2.5_cf_1": 20,
                "humidity": 50,
                "temperature": 0,
                "rssi": 0,
                "analog_input": 0,
                "firmware_version": "7.0",
                **values,
            }
        },
    )


async def setup(hass, item):
    await hass.config_entries.async_setup(item.entry_id)
    await hass.async_block_till_done()


async def test_upgrade_keeps_registries_and_attributes(hass, aioclient_mock):
    item = entry(hass)
    registry = er.async_get(hass)
    old = registry.async_get_or_create(
        "sensor",
        DOMAIN,
        "42_air_quality_index",
        suggested_object_id="custom_air_quality",
        config_entry=item,
    )
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=item.entry_id, identifiers={(DOMAIN, "42")}, name="Old station"
    )
    respond(aioclient_mock)
    await setup(hass, item)
    assert item.state == config_entries.ConfigEntryState.LOADED
    state = hass.states.get(old.entity_id)
    assert state.state == "56"
    assert state.attributes["status"] == "calculating (55 mins left)"
    assert state.attributes["adc"] == state.attributes["rssi"] == 0
    assert registry.async_get(old.entity_id).device_id == device.id
    entities = er.async_entries_for_config_entry(registry, item.entry_id)
    assert {entity.unique_id.split("_", 1)[1] for entity in entities} == {
        "air_quality_index",
        "aqi_raw",
        "pm25",
        "pm1",
        "pm10",
        "humidity",
        "pressure",
        "temp",
    }
    assert sum(entity.disabled_by is None for entity in entities) == 1
    assert item.runtime_data.data["temperature"] == -8
    assert item.runtime_data.data["pressure"] is None
    assert item.runtime_data.data["humidity"] == 54

    aioclient_mock.clear_requests()
    aioclient_mock.get(f"{URL}/42", status=503)
    await item.runtime_data.async_refresh()
    assert hass.states.get(old.entity_id).state == STATE_UNAVAILABLE
    aioclient_mock.clear_requests()
    respond(aioclient_mock)
    await item.runtime_data.async_refresh()
    assert hass.states.get(old.entity_id).state == "56"
    assert "hardware" not in aioclient_mock.mock_calls[0][1].query["fields"]
    coordinator = item.runtime_data
    assert await hass.config_entries.async_unload(item.entry_id)
    assert not list(coordinator.async_contexts())


@pytest.mark.parametrize("age", [timedelta(days=1, minutes=1), timedelta(minutes=91)])
async def test_stale_station(hass, aioclient_mock, age):
    item = entry(hass)
    respond(aioclient_mock, last_seen=int((dt_util.utcnow() - age).timestamp()))
    await setup(hass, item)
    assert (
        hass.states.get("sensor.test_station_air_quality_index").state
        == STATE_UNAVAILABLE
    )


async def test_nulls_and_zero(hass, aioclient_mock):
    item = entry(hass)
    respond(aioclient_mock, humidity=0, **{"pm2.5_atm": None, "pm2.5_cf_1": 0})
    await setup(hass, item)
    data = item.runtime_data.data
    assert data["raw_aqi"] is None and data["corrected_aqi"] == 32
    assert data["humidity"] == 4


async def test_stations_use_their_own_keys(hass, aioclient_mock):
    first = entry(hass)
    respond(aioclient_mock)
    await setup(hass, first)
    second = entry(hass, "43", key="fixture-private")
    respond(aioclient_mock, "43")
    await setup(hass, second)
    one, two = aioclient_mock.mock_calls
    assert one[3]["X-API-Key"] != two[3]["X-API-Key"]
    assert "read_key" not in one[1].query
    assert two[1].query["read_key"] == second.data["key"]
    assert await hass.config_entries.async_unload(first.entry_id)
    assert second.state == config_entries.ConfigEntryState.LOADED


@pytest.mark.parametrize(
    ("version", "id_field"),
    [(1, "id"), (2, "node_id"), (3, "pa_sensor_id"), (4, "pa_sensor_id")],
)
async def test_legacy_reauth_in_place(hass, aioclient_mock, version, id_field):
    old = {
        id_field: "42",
        "title": "Test Station",
        "hidden": True,
        "key": "fixture-private",
    }
    item = MockConfigEntry(
        domain=DOMAIN,
        title="Test Station",
        unique_id="purpleair_42",
        version=version,
        data=old if version < 4 else {**old, "api_version": 0, "api_key": ""},
    )
    item.add_to_hass(hass)
    await setup(hass, item)
    assert item.version == 4
    assert aioclient_mock.call_count == 0
    flow = hass.config_entries.flow.async_progress_by_handler(DOMAIN)[0]
    assert flow["step_id"] == "reauth_confirm"
    respond(aioclient_mock, private=1)
    result = await hass.config_entries.flow.async_configure(
        flow["flow_id"], {"api_key": "fixture-new"}
    )
    assert result["reason"] == "reauth_successful"
    await hass.async_block_till_done()
    assert hass.config_entries.async_entries(DOMAIN) == [item]
    assert item.state == config_entries.ConfigEntryState.LOADED
    assert item.data["api_version"] == 1
    assert item.data["key"] == old["key"]


async def test_setup_and_duplicate(hass, aioclient_mock):
    respond(aioclient_mock)
    flow = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    result = await hass.config_entries.flow.async_configure(
        flow["flow_id"], {"id": "42", "api_key": "fixture"}
    )
    assert result["type"] == "create_entry"
    await hass.async_block_till_done()
    item = result["result"]
    assert item.unique_id == "purpleair_42"
    flow = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    duplicate = await hass.config_entries.flow.async_configure(
        flow["flow_id"], {"id": "042"}
    )
    assert duplicate["reason"] == "already_configured"


@pytest.mark.parametrize(
    ("status", "error"),
    [
        (403, "invalid_auth"),
        (404, "station_not_found"),
        (429, "rate_limited"),
        (500, "cannot_connect"),
    ],
)
async def test_setup_error(hass, aioclient_mock, status, error):
    aioclient_mock.get(f"{URL}/42", status=status)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "user"}, data={"id": "42", "api_key": "fixture"}
    )
    assert result["errors"] == {"base": error}


async def test_reconfigure_preserves_entry_and_saved_private_key(hass, aioclient_mock):
    item = entry(hass, key="fixture-private")
    respond(aioclient_mock, private=1)
    await setup(hass, item)
    flow = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "reconfigure", "entry_id": item.entry_id}
    )
    assert flow["type"] == "form"
    result = await hass.config_entries.flow.async_configure(
        flow["flow_id"], {"api_key": "replacement"}
    )
    assert result["reason"] == "reconfigure_successful"
    await hass.async_block_till_done()
    assert hass.config_entries.async_entries(DOMAIN) == [item]
    assert item.data["api_key"] == "replacement"
    assert item.data["key"] == "fixture-private"
    assert aioclient_mock.mock_calls[-1][3]["X-API-Key"] == "replacement"


async def test_poll_auth_failure_starts_reauth(hass, aioclient_mock):
    item = entry(hass)
    respond(aioclient_mock)
    await setup(hass, item)
    aioclient_mock.clear_requests()
    aioclient_mock.get(f"{URL}/42", status=403)
    await item.runtime_data.async_refresh()
    await hass.async_block_till_done()
    (flow,) = hass.config_entries.flow.async_progress_by_handler(DOMAIN)
    assert flow["step_id"] == "reauth_confirm"
    assert flow["context"]["entry_id"] == item.entry_id


async def test_setup_retries_service_failure(hass, aioclient_mock):
    item = entry(hass)
    aioclient_mock.get(f"{URL}/42", status=503)
    await setup(hass, item)
    assert item.state == config_entries.ConfigEntryState.SETUP_RETRY
    assert not hass.config_entries.flow.async_progress_by_handler(DOMAIN)


async def test_two_distinct_keys_require_explicit_choice(hass, aioclient_mock):
    respond(aioclient_mock)
    first = entry(hass)
    await setup(hass, first)
    respond(aioclient_mock, "43")
    second = entry(hass, "43")
    await setup(hass, second)
    flow = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})

    assert any(
        isinstance(key, probatio.Required) and key == "api_key"
        for key in flow["data_schema"].schema
    )


async def test_confidence_changes_without_blocking_aqi_or_temperature(
    hass, aioclient_mock
):
    item = entry(hass)
    registry = er.async_get(hass)
    temp = registry.async_get_or_create(
        "sensor",
        DOMAIN,
        "42_temp",
        suggested_object_id="weather_card_temperature",
        config_entry=item,
    )
    respond(aioclient_mock)
    await setup(hass, item)
    aqi_id = "sensor.test_station_air_quality_index"
    baseline = hass.states.get(aqi_id)
    assert baseline.attributes["low_confidence"] is None
    baseline_temp = hass.states.get(temp.entity_id)
    assert baseline_temp.state not in ("unknown", STATE_UNAVAILABLE)

    for value, score, low in [
        (89, 89, True),
        (0, 0, True),
        (90, 90, False),
        (100, 100, False),
        (-1, None, None),
        (101, None, None),
        ("invalid", None, None),
        (False, None, None),
        (None, None, None),
    ]:
        aioclient_mock.clear_requests()
        respond(aioclient_mock, confidence=value, temperature=45)
        await item.runtime_data.async_refresh()
        state = hass.states.get(aqi_id)
        assert state.state == baseline.state
        assert state.attributes["confidence"] == score
        assert state.attributes["low_confidence"] is low
        assert item.runtime_data.data["temperature"] == 37
        assert hass.states.get(temp.entity_id).state not in (
            baseline_temp.state,
            "unknown",
            STATE_UNAVAILABLE,
        )
        [call] = aioclient_mock.mock_calls
        assert "confidence" in call[1].query["fields"].split(",")
