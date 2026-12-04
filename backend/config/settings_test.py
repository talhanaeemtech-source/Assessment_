"""Test settings: deterministic, DEBUG on, no real provider credentials."""

import os

os.environ["DJANGO_DEBUG"] = "true"
os.environ["DJANGO_SECRET_KEY"] = "test-secret-key"  # noqa: S105 - test only
os.environ["ORS_API_KEY"] = "test-ors-key"

from config.settings import *  # noqa: F403
