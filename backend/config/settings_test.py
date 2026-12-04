"""Test settings: deterministic, DEBUG on, no real provider credentials."""

import os

os.environ["DJANGO_DEBUG"] = "true"
os.environ["DJANGO_SECRET_KEY"] = "test-secret-key"  # noqa: S105 - test only
os.environ["ORS_API_KEY"] = "test-ors-key"
# Throttling is exercised explicitly; keep it out of the way of other tests.
os.environ["THROTTLE_ANON"] = "10000/minute"
os.environ["THROTTLE_ANALYSIS"] = "10000/minute"
os.environ["THROTTLE_GEOCODING"] = "10000/minute"

from config.settings import *  # noqa: F403
