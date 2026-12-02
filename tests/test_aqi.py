from datetime import UTC, datetime, timedelta

import pytest

from custom_components.purpleair.aqi import RollingHour, aqi, corrected_pm, number


@pytest.mark.parametrize(
    ("pm", "expected"),
    [
        (0, 0),
        (9.099, 50),
        (9.1, 51),
        (35.4, 100),
        (35.5, 101),
        (55.4, 150),
        (55.5, 151),
        (125.4, 200),
        (125.5, 201),
        (225.4, 300),
        (225.5, 301),
        (325.4, 500),
        (425.3, 699),
        (-0.1, 0),
        (0.45, 2),
        (4.5, 25),
    ],
)
def test_index(pm, expected):
    assert aqi(pm) == expected


@pytest.mark.parametrize(
    ("cf1", "rh", "expected"),
    [
        (0, 100, 0),
        (20, 50, 11.92),
        (569, 50, 299.596),
        (590, 50, 345.6523696),
        (611, 50, 400.120141),
    ],
)
def test_published_correction(cf1, rh, expected):
    assert corrected_pm(cf1, rh) == pytest.approx(expected, abs=0.001)


def test_window_deduplicates_and_expires():
    history = RollingHour()
    start = datetime(2026, 1, 1, tzinfo=UTC)
    for minute in range(0, 60, 5):
        _, status = history.update(start + timedelta(minutes=minute), 30, 50)
    assert status == "stable"
    assert history.update(start + timedelta(minutes=55), 30, 50)[1] == "stable"
    assert len(history.samples) == 12
    assert history.update(start + timedelta(days=1), 0, 0) == (
        aqi(5.75),
        "calculating (55 mins left)",
    )
    assert len(history.samples) == 1


@pytest.mark.parametrize("value", [None, True, "", float("nan"), float("inf")])
def test_missing_measurements(value):
    assert number(value) is None
    assert number(0) == number("0") == 0
