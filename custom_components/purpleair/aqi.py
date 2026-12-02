"""Rolling PurpleAir PM2.5 estimates on the US EPA's 2024 AQI scale."""

from collections import deque
from datetime import datetime, timedelta
from math import floor, isfinite
from statistics import fmean

# Concentrations in tenths of a microgram per cubic meter.
BREAKPOINTS = (
    (0, 90, 0, 50),
    (91, 354, 51, 100),
    (355, 554, 101, 150),
    (555, 1254, 151, 200),
    (1255, 2254, 201, 300),
    (2255, 3254, 301, 500),
)


def aqi(pm: float) -> int:
    """Truncate PM to tenths and round the interpolated index half up."""
    concentration = int(max(0, pm) * 10)
    # Beyond 500 the EPA continues the slope of the hazardous category.
    low, high, first, last = next(
        (row for row in BREAKPOINTS if concentration <= row[1]), BREAKPOINTS[-1]
    )
    return first + floor((concentration - low) * (last - first) / (high - low) + 0.5)


def corrected_pm(cf1: float, rh: float) -> float:
    """Barkjohn et al. (2022), equations 1–3 for CF=1 and on-board humidity."""
    linear = 0.524 * cf1 - 0.0862 * rh + 5.75
    if cf1 < 570:
        return max(0, linear)
    quadratic = 0.000421 * cf1**2 + 0.392 * cf1 + 3.44
    if cf1 >= 611:
        return quadratic
    weight = 0.0244 * cf1 - 13.9
    return weight * quadratic + (1 - weight) * linear


def number(value: object) -> float | None:
    """Preserve real zeroes and reject absent or non-finite measurements."""
    if not isinstance(value, (int, float, str)) or isinstance(value, bool):
        return None
    try:
        parsed = float(value)
        return parsed if isfinite(parsed) else None
    except ValueError, OverflowError:
        return None


class RollingHour:
    """One sample per station observation, retained for one hour."""

    def __init__(self) -> None:
        self.samples: deque[tuple[datetime, float, float]] = deque()

    def update(self, seen: datetime, cf1: float, rh: float) -> tuple[int, str]:
        samples = self.samples
        while samples and samples[0][0] <= seen - timedelta(hours=1):
            samples.popleft()
        if not samples or seen > samples[-1][0]:
            samples.append((seen, cf1, rh))
        pm = corrected_pm(fmean(s[1] for s in samples), fmean(s[2] for s in samples))
        # On five-minute polling, 12 distinct readings span about 55 minutes.
        minutes = (samples[-1][0] - samples[0][0]).total_seconds() / 60
        remaining = max(0, 12 - len(samples), round((55 - minutes) / 5)) * 5
        status = f"calculating ({remaining} mins left)" if remaining else "stable"
        return aqi(pm), status
