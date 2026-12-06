"""Helpers to load anonymized history and rebuild snapshots."""

from __future__ import annotations

import bisect
import csv
import gzip
import importlib.util
import io
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = Path(__file__).parent / "fixtures"


def load_algorithm():
    """Import algorithm.py without importing Home Assistant."""
    name = "zel_algorithm"
    if name in sys.modules:
        return sys.modules[name]
    path = ROOT / "custom_components" / "zero_export_limiter" / "algorithm.py"
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


alg = load_algorithm()

# Configuration of the reference installation (anonymized keys).
REFERENCE_INVERTERS = {
    "inv_a": alg.InverterParams("inv_a", 1600, 50, 4, True, 8, 20, 8, 0.10),
    "inv_b": alg.InverterParams("inv_b", 1000, 30, 2, True, 8, 20, 8, 0.10),
    "inv_c": alg.InverterParams("inv_c", 500, 15, 1, False, 10, 10, 15, 0.12),
}
MARGIN = 15.0


def read_rows(path: Path) -> list[tuple[float, str, str]]:
    """Rows (t, key, state) sorted by time."""
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8", newline="") as fh:
        text = fh.read()
    rows = [
        (float(r["t"]), r["key"], r["state"]) for r in csv.DictReader(io.StringIO(text))
    ]
    rows.sort(key=lambda r: r[0])
    return rows


@dataclass
class Timeline:
    """State of every key at any time (step function)."""

    times: dict[str, list[float]]
    values: dict[str, list[str]]

    @classmethod
    def from_rows(cls, rows: list[tuple[float, str, str]]) -> Timeline:
        times: dict[str, list[float]] = {}
        values: dict[str, list[str]] = {}
        for t, key, state in rows:
            times.setdefault(key, []).append(t)
            values.setdefault(key, []).append(state)
        return cls(times, values)

    def at(self, key: str, t: float) -> str:
        ts = self.times.get(key)
        if not ts:
            return "unknown"
        i = bisect.bisect_right(ts, t) - 1
        return self.values[key][i] if i >= 0 else "unknown"

    def changes(self, key: str) -> list[tuple[float, str]]:
        return list(zip(self.times.get(key, []), self.values.get(key, []), strict=True))


def ha_states(tl: Timeline, t: float) -> dict[str, str]:
    """States dict with the entity ids of the anonymized reference automation."""
    out = {"sensor.grid_power": tl.at("grid", t)}
    for key in REFERENCE_INVERTERS:
        for field in ("limit", "ac", "dc", "reachable", "producing"):
            domain = {"limit": "number", "reachable": "binary_sensor",
                      "producing": "binary_sensor"}.get(field, "sensor")
            out[f"{domain}.{key}_{field}"] = tl.at(f"{key}.{field}", t)
        for i in range(1, 5):
            out[f"sensor.{key}_in{i}_power"] = tl.at(f"{key}.in{i}", t)
    return out


def _f(value: str, default: float) -> float:
    try:
        return float(value)
    except ValueError:
        return default


def snapshot(tl: Timeline, key: str, t: float):
    """InverterSnapshot as the integration would read it (same rules as v13)."""
    params = REFERENCE_INVERTERS[key]
    limit_state = tl.at(f"{key}.limit", t)
    try:
        limit = float(limit_state)
    except ValueError:
        limit = None
    active = (
        tl.at(f"{key}.reachable", t) == "on"
        and tl.at(f"{key}.producing", t) == "on"
        and limit is not None
    )
    inputs = (
        tuple(_f(tl.at(f"{key}.in{i}", t), 0.0) for i in range(1, params.n_inputs + 1))
        if params.per_input
        else None
    )
    return alg.InverterSnapshot(
        active=active,
        limit=limit,
        ac=_f(tl.at(f"{key}.ac", t), 0.0),
        dc=_f(tl.at(f"{key}.dc", t), 0.0),
        inputs=inputs,
    )


def all_snapshots(tl: Timeline, t: float):
    return [(REFERENCE_INVERTERS[k], snapshot(tl, k, t)) for k in REFERENCE_INVERTERS]
