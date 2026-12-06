"""Export and anonymize Home Assistant history for replay tests.

Read-only: uses the REST history API. The mapping file (kept OUTSIDE the
repository) maps anonymous keys to your real entity ids, for example:

{
  "grid": "sensor.my_meter_power",
  "inverters": {
    "inv_a": {"limit": "number.x_limit_nonpersistent_absolute",
              "ac": "sensor.x_power", "dc": "sensor.x_powerdc",
              "inputs": ["sensor.x_ch1_power", "sensor.x_ch2_power"],
              "reachable": "binary_sensor.x_reachable",
              "producing": "binary_sensor.x_producing"}
  }
}

Output: CSV with columns ``t,key,state`` where ``t`` is seconds since the
start of the period and ``key`` an anonymous name such as ``inv_a.limit``
or ``inv_a.in2``. No entity id, address or serial number is written.

Usage:
  python tools/export_history.py --url http://homeassistant.local:8123 \
      --token-file ~/.ha_token --mapping mapping.json \
      --start 2026-01-01T07:00:00+01:00 --end 2026-01-01T18:00:00+01:00 \
      --out tests/fixtures/day.csv
"""

from __future__ import annotations

import argparse
import csv
import json
import urllib.parse
import urllib.request
from datetime import datetime


def _keys(mapping: dict) -> dict[str, str]:
    """entity_id -> anonymous key."""
    out = {mapping["grid"]: "grid"}
    for inv, ents in mapping["inverters"].items():
        for name, value in ents.items():
            if name == "inputs":
                for i, ent in enumerate(value, start=1):
                    out[ent] = f"{inv}.in{i}"
            else:
                out[value] = f"{inv}.{name}"
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--url", required=True)
    parser.add_argument("--token-file", required=True)
    parser.add_argument("--mapping", required=True)
    parser.add_argument("--start", required=True)
    parser.add_argument("--end", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    with open(args.token_file, encoding="utf-8") as fh:
        token = fh.read().strip()
    with open(args.mapping, encoding="utf-8") as fh:
        keys = _keys(json.load(fh))

    query = urllib.parse.urlencode(
        {
            "end_time": args.end,
            "filter_entity_id": ",".join(keys),
            "minimal_response": "",
            "no_attributes": "",
            "significant_changes_only": "0",
        }
    )
    url = (
        f"{args.url.rstrip('/')}/api/history/period/"
        f"{urllib.parse.quote(args.start)}?{query}"
    )
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}"})
    with urllib.request.urlopen(req, timeout=300) as resp:
        data = json.load(resp)

    start = datetime.fromisoformat(args.start)
    rows: list[tuple[float, str, str]] = []
    for series in data:
        entity_id = series[0]["entity_id"]
        key = keys[entity_id]
        for item in series:
            ts = datetime.fromisoformat(item["last_changed"])
            rows.append((max(0.0, (ts - start).total_seconds()), key, item["state"]))
    rows.sort()

    with open(args.out, "w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["t", "key", "state"])
        for t, key, state in rows:
            writer.writerow([f"{t:.3f}", key, state])
    print(f"{len(rows)} rows written to {args.out}")


if __name__ == "__main__":
    main()
