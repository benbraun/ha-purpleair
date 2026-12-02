"""Constants shared by the PurpleAir config flow and integration."""

from datetime import timedelta

DOMAIN = "purpleair"
POLL_INTERVAL = timedelta(minutes=5)
MAX_AGE = timedelta(minutes=90)
