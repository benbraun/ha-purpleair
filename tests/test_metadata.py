import json
from pathlib import Path

from homeassistant.components.marketplace.repositories.integration import (
    _check_loadable_manifest,
)
from homeassistant.components.marketplace.utils.validate import (
    REPOSITORY_MANIFEST_VALUES,
)

from custom_components.purpleair.sensor_descriptions import (
    AQI_DESCRIPTION,
    SIMPLE_SENSOR_DESCRIPTIONS,
)

ROOT = Path(__file__).resolve().parents[1]
COMPONENT = ROOT / "custom_components/purpleair"


def test_marketplace_and_translations():
    package = json.loads((ROOT / "hacs.json").read_text())
    for name, value in package.items():
        REPOSITORY_MANIFEST_VALUES[name](value)
    manifest = json.loads((COMPONENT / "manifest.json").read_text())
    assert manifest["domain"] == COMPONENT.name
    _check_loadable_manifest(COMPONENT, "purpleair")
    strings = json.loads((COMPONENT / "strings.json").read_text())
    assert strings == json.loads((COMPONENT / "translations/en.json").read_text())
    assert set(strings["entity"]["sensor"]) == {
        desc.translation_key for desc in (AQI_DESCRIPTION, *SIMPLE_SENSOR_DESCRIPTIONS)
    }
