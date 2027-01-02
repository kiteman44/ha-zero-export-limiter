"""Sidebar panel: registration and websocket commands."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
from homeassistant.components.frontend import DATA_PANELS
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import async_mock_service

from custom_components.zero_export_limiter import panel

from .test_integration import _setup, _states


@pytest.fixture
async def ws(hass: HomeAssistant, hass_ws_client):
    """Integration loaded with one throttled inverter, and a client."""
    _states(hass, 100, limit=400, ac=200)
    entry = await _setup(hass)
    client = await hass_ws_client(hass)

    async def call(**msg):
        await client.send_json_auto_id(msg)
        return await client.receive_json()

    return entry, call


async def test_panel_registered_and_removed(hass: HomeAssistant, ws) -> None:
    entry, _ = ws
    assert "zero-export-limiter" in hass.data[DATA_PANELS]
    await hass.config_entries.async_reload(entry.entry_id)
    assert "zero-export-limiter" in hass.data[DATA_PANELS]
    await hass.config_entries.async_remove(entry.entry_id)
    assert "zero-export-limiter" not in hass.data[DATA_PANELS]


async def test_files_are_served(hass: HomeAssistant, ws, hass_client_no_auth) -> None:
    client = await hass_client_no_auth()
    for name in ("panel.js", "i18n.js", "flows.js"):
        assert (await client.get(f"/zero_export_limiter_panel/{name}")).status == 200


async def test_info(ws) -> None:
    _, call = ws
    info = (await call(type="zero_export_limiter/info"))["result"]
    assert info["settings"]["margin"] == {
        "min": -500, "max": 500, "step": 1, "unit": "W", "value": 15, "default": 15,
    }
    assert info["settings"]["stop_action"]["options"] == ["max", "keep"]
    assert len(info["settings"]) == 20
    inv = info["inverters"][0]
    assert inv["values"]["max_power"] == 1000
    assert inv["values"]["down_threshold"] == 10
    assert all(info["entities"].values())


async def test_save_both_kinds_never_raises_limits(hass: HomeAssistant, ws) -> None:
    """Settings and inverter saved together: two reloads, inverters never released."""
    calls = async_mock_service(hass, "number", "set_value")
    entry, call = ws
    sub_id = next(iter(entry.subentries))
    result = await call(
        type="zero_export_limiter/save",
        settings={"confirm_delay": 10, "max_commands": 4},
        inverters={sub_id: {"min_limit": 50, "up_threshold": 25, "down_threshold": 10}},
    )
    assert result["result"] == {"errors": {}}
    await hass.async_block_till_done()
    assert calls == []
    controller = entry.runtime_data
    assert controller.cfg["confirm_delay"] == 10
    assert controller.cfg["max_commands"] == 4
    params = controller.inverters[sub_id].params
    assert (params.min_w, params.up_threshold) == (50, 25)
    assert "down_threshold" not in entry.subentries[sub_id].data  # left at its default


@pytest.mark.parametrize(
    ("settings", "inverter", "error"),
    [
        ({"margin": 9999}, {}, "margin"),
        ({"unknown": 1}, {}, "unknown"),
        ({"failsafe_action": "explode"}, {}, "failsafe_action"),
        ({"eta_min": 1, "eta_max": 0.9}, {}, "base"),
        ({}, {"min_limit": 2000}, "min_limit"),
        ({}, {"limit_entity": "number.other"}, "limit_entity"),
    ],
)
async def test_save_refuses_bad_values(ws, settings, inverter, error) -> None:
    entry, call = ws
    sub_id = next(iter(entry.subentries))
    before = dict(entry.options), dict(entry.subentries[sub_id].data)
    result = await call(
        type="zero_export_limiter/save",
        settings={"jump": 33, **settings},
        inverters={sub_id: inverter} if inverter else {},
    )
    assert any(k.endswith(error) for k in result["result"]["errors"])
    assert (dict(entry.options), dict(entry.subentries[sub_id].data)) == before


async def test_admin_only(hass: HomeAssistant, ws, hass_ws_client, hass_read_only_access_token) -> None:
    client = await hass_ws_client(hass, hass_read_only_access_token)
    for command in ("info", "save"):
        await client.send_json_auto_id({"type": f"zero_export_limiter/{command}"})
        assert (await client.receive_json())["error"]["code"] == "unauthorized"


def test_module_addresses_follow_the_version() -> None:
    """Browsers must not mix files of two versions."""
    root = Path(panel.__file__).parent
    version = json.loads((root / "manifest.json").read_text(encoding="utf-8"))["version"]
    source = (root / "frontend" / "panel.js").read_text(encoding="utf-8")
    assert re.findall(r'from "\./\w+\.js\?v=([^"]+)"', source) == [version, version]
