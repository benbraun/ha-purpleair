# PurpleAir for Home Assistant

Track a PurpleAir station using its numeric sensor index and a PurpleAir API read key. The integration polls every five minutes and enables the corrected PM2.5 Air Quality Index by default. Seven additional entities are available in the device's sensor list.

Requires Home Assistant Core **2026.11.1** or later. This is a fork of Joshua Harley's MIT-licensed integration. It keeps the original `purpleair` domain and registry identifiers. [Upstream repository](https://gitlab.com/gibwar/home-assistant-purpleair) · [License](LICENSE.txt)

## Install

1. In **Settings → Marketplace**, add `https://github.com/benbraun/ha-purpleair` as a custom integration repository and install its release. Follow the restart prompt if shown.
2. In **Settings → Devices & services → Add integration**, select **PurpleAir**. Enter the numeric sensor index and your API **read** key. Private stations also need their station-specific read key.
3. To add another station, repeat the second step. If all existing stations use the same API key, you can reuse it by leaving the API key field blank. To rotate keys, open the station entry and choose **Reconfigure**.

PurpleAir charges API points according to the fields and stations queried. The integration makes one readings request per configured station per poll and includes device metadata on the first successful poll and about once per day. Setup uses an additional station lookup. [Get an API key](https://develop.purpleair.com/dashboards/keys) · [Station indices and private read keys](https://community.purpleair.com/t/sensor-indexes-and-read-keys/4000) · [PurpleAir API usage](https://community.purpleair.com/t/how-to-make-efficient-api-calls/6906)

## Switch an existing installation

Keep your configured PurpleAir stations in **Settings → Devices & services**. They hold the credentials and the registry associations used by dashboards and history. The repository shown under **Settings → Marketplace** controls which code receives updates.

1. Make a restorable Home Assistant backup. Record the current source and version, station entry IDs, device and entity IDs, and one recent reading. Confirm the new release is available and the Marketplace can access the new repository.
2. For a manual install, move the old `custom_components/purpleair` directory outside `custom_components` and install this release. For a Marketplace-managed install, first disable automatic updates for the old source. Move its directory outside `custom_components` and restart Core. On startup Core 2026.11.3 reconciles the missing directory and marks the old repository uninstalled. Expect a temporary integration setup failure during this step. Verify the old source is uninstalled before installing the fork. If reconciliation fails, restore the previous directory and restart.
3. Install this repository's tagged release into `custom_components/purpleair`. Restart Core to load the replacement. Check that Marketplace lists only the new source as installed and that the same entities receive fresh readings with their existing IDs. Existing v1 API stations reuse their saved keys. A station from the retired legacy API prompts for credentials in Repairs.
4. For rollback, restore the pre-switch Home Assistant backup, including the previous files, Marketplace state and registries. After verification, remove the temporary copy of the component.

The source switch involves a restart and a brief gap in new readings. [Home Assistant Marketplace](https://www.home-assistant.io/integrations/marketplace/) · [Core 2026.11.3 install reconciliation](https://github.com/home-assistant/core/blob/2026.11.3/homeassistant/components/marketplace/utils/data.py)

## Readings

| Entity | Calculation or source |
| --- | --- |
| Air Quality Index | Rolling one-hour mean of sampled CF=1 PM2.5 and on-board humidity, corrected using the extended U.S.-wide PurpleAir equation, then converted to the 2024 U.S. AQI scale. |
| Air Quality Index (Raw) | The most recent uncorrected atmospheric PM2.5 concentration mapped to the same AQI scale. |
| PM 1.0, PM 2.5, PM 10.0 | Atmospheric particulate concentrations in µg/m³. |
| Temperature, humidity | Approximate ambient values using the upstream housing adjustments of −8 °F and +4 percentage points. The AQI correction uses the original on-board humidity. |
| Pressure | The station's pressure in hPa. |

The corrected index is a rolling estimate, distinct from AirNow's official NowCast. It starts with the first usable observation after a restart. The `status` attribute reports warm-up as readings accumulate. Repeated timestamps count once. The AQI also retains the legacy `last_seen`, `adc`, `rssi` and `uptime` attributes. A failed poll or an observation over 90 minutes old makes the station's measurements unavailable. A missing measurement affects only entities that depend on it.

The corrected AQI entity also reports the latest PurpleAir particle-channel `confidence` score (0–100). Its `low_confidence` attribute is true below 90 and false at 90 or above. Both attributes are null when the score is missing or invalid. The score describes the latest station report. The AQI still includes every usable sample in its rolling hour, and temperature updates independently. Single-channel models can report a fixed score of 30. [PurpleAir confidence scores](https://community.purpleair.com/t/the-confidence-score/5193)

Version 4 changes AQI values for some concentrations. For example, an uncorrected PM2.5 concentration of 9.0 µg/m³ now gives a raw AQI of 50. Existing recorder history retains the old values. [EPA AQI breakpoints](https://aqs.epa.gov/aqsweb/documents/codetables/aqi_breakpoints.html) · [Extended CF=1 correction](https://doi.org/10.3390/s22249669) · [PurpleAir field definitions](https://community.purpleair.com/t/api-fields-descriptions/4652)

## Development

With Python 3.14, run the following from the repository root. The tests run Home Assistant with simulated PurpleAir responses.

```sh
python3.14 -m venv .venv
.venv/bin/python -m pip install -r requirements-test.txt
.venv/bin/ruff check .
.venv/bin/ruff format --check .
.venv/bin/python -m pytest -q --timeout=60
```
