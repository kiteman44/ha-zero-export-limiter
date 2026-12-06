"""Fixtures for tests that run inside Home Assistant.

The pytest_homeassistant_custom_component plugin is loaded automatically
through its entry point.
"""

import pytest


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Allow loading custom_components/zero_export_limiter."""
    return
