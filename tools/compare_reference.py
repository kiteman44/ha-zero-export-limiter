"""Compare observation-mode decisions with the limits set by a reference controller.

Use it while the integration runs in observation mode next to the automation
(or other tool) that still drives the inverters. Read-only: it only uses the
REST history API.

What is compared, for each inverter:

* reference changes: the history of the limit ``number`` entity, i.e. the
  limits actually applied by the reference controller. Changes smaller than
  ``--noise`` (limit quantization by the inverter) are ignored.
* integration decisions: the history of the "Last decision" sensor; every
  decision whose attribute ``send`` is true for that inverter is a command
  the integration would have sent.

Each decision is paired with the nearest unmatched reference change within
``--window`` seconds. A pair is "same" when both values differ by at most
``--tolerance`` W, otherwise "different". Unpaired events are reported as
"integration only" or "reference only".

The mapping file (keep it OUTSIDE the repository) names the entities:

{
  "decision_sensor": "sensor.zero_export_limiter_last_decision",
  "inverters": {
    "Inverter A": {"reference_limit": "number.a_limit_nonpersistent_absolute"},
    "Inverter B": {"reference_limit": "number.b_limit_nonpersistent_absolute"}
  }
}

The inverter names are the names given in the integration.

Usage:
  python tools/compare_reference.py --url http://homeassistant.local:8123 \
      --token-file ~/.ha_token --mapping compare.json \
      --start 2026-01-01T07:00:00+01:00 --end 2026-01-01T18:00:00+01:00 \
      [--csv events.csv]
"""

from __future__ import annotations

import argparse
import csv
import json
import statistics
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class Event:
    """A limit change (reference) or a command decision (integration)."""

    t: datetime
    value: float
    branch: str = ""
    matched: Event | None = None


@dataclass
class Report:
    """Result of the comparison for one inverter."""

    name: str
    reference: list[Event] = field(default_factory=list)
    decisions: list[Event] = field(default_factory=list)
    rate_limited: int = 0
    same: list[tuple[Event, Event]] = field(default_factory=list)
    different: list[tuple[Event, Event]] = field(default_factory=list)

    @property
    def integration_only(self) -> list[Event]:
        return [d for d in self.decisions if d.matched is None]

    @property
    def reference_only(self) -> list[Event]:
        return [r for r in self.reference if r.matched is None]


# ------------------------------------------------------------------ parsing


def _number(state: str) -> float | None:
    try:
        return float(state)
    except (TypeError, ValueError):
        return None


def reference_changes(history: list[dict], noise: float) -> list[Event]:
    """Limit changes of the reference controller, quantization noise removed."""
    out: list[Event] = []
    last: float | None = None
    for item in history:
        value = _number(item.get("state"))
        if value is None:
            continue
        if last is not None and abs(value - last) <= noise:
            continue
        if last is not None:
            out.append(Event(datetime.fromisoformat(item["last_changed"]), value))
        last = value
    return out


def decisions(history: list[dict], name: str) -> tuple[list[Event], int]:
    """Commands the integration decided for ``name`` and the rate-limited count."""
    out: list[Event] = []
    limited = 0
    seen: set[str] = set()
    for item in history:
        attrs = item.get("attributes") or {}
        stamp = attrs.get("time")
        inv = (attrs.get("inverters") or {}).get(name)
        if not stamp or not inv or stamp in seen:
            continue
        seen.add(stamp)
        if inv.get("reason") == "rate_limited":
            limited += 1
        if inv.get("send") and inv.get("new") is not None:
            out.append(
                Event(datetime.fromisoformat(stamp), float(inv["new"]), attrs.get("branch", ""))
            )
    return out, limited


# ----------------------------------------------------------------- matching


def match(report: Report, window: float, tolerance: float) -> None:
    """Pair decisions and reference changes.

    Pairs with the same value are made first, closest in time first, so that
    two quick successive commands are not paired crosswise; the remaining
    events are then paired by time only.
    """
    candidates = sorted(
        (abs(dec.value - ref.value) > tolerance, abs((ref.t - dec.t).total_seconds()), i, j)
        for i, dec in enumerate(report.decisions)
        for j, ref in enumerate(report.reference)
        if abs((ref.t - dec.t).total_seconds()) <= window
    )
    for _differs, _gap, i, j in candidates:
        dec, ref = report.decisions[i], report.reference[j]
        if dec.matched is not None or ref.matched is not None:
            continue
        dec.matched, ref.matched = ref, dec
        if abs(dec.value - ref.value) <= tolerance:
            report.same.append((dec, ref))
        else:
            report.different.append((dec, ref))
    report.same.sort(key=lambda p: p[0].t)
    report.different.sort(key=lambda p: p[0].t)


# ------------------------------------------------------------------- output


def summary(report: Report) -> str:
    lines = [f"== {report.name}"]
    lines.append(
        f"  reference changes: {len(report.reference)}   "
        f"integration commands: {len(report.decisions)}   "
        f"rate limited: {report.rate_limited}"
    )
    lines.append(
        f"  same: {len(report.same)}   different: {len(report.different)}   "
        f"integration only: {len(report.integration_only)}   "
        f"reference only: {len(report.reference_only)}"
    )
    pairs = report.same + report.different
    if pairs:
        gaps = [(ref.t - dec.t).total_seconds() for dec, ref in pairs]
        diffs = [dec.value - ref.value for dec, ref in pairs]
        lines.append(
            f"  delay reference - integration: median {statistics.median(gaps):+.1f} s"
            f" (min {min(gaps):+.1f}, max {max(gaps):+.1f})"
        )
        lines.append(
            f"  value integration - reference: median {statistics.median(diffs):+.0f} W,"
            f" mean |diff| {statistics.mean(abs(d) for d in diffs):.0f} W"
        )
    for dec, ref in sorted(report.different, key=lambda p: -abs(p[0].value - p[1].value))[:5]:
        lines.append(
            f"    {dec.t.astimezone():%H:%M:%S} {dec.branch:<6} integration {dec.value:.0f} W"
            f" / reference {ref.value:.0f} W"
        )
    return "\n".join(lines)


def write_csv(path: str, reports: list[Report]) -> None:
    rows = []
    for rep in reports:
        for dec in rep.decisions:
            ref = dec.matched
            rows.append(
                (dec.t, rep.name, "integration", dec.branch, dec.value,
                 ref.value if ref else "", (ref.t - dec.t).total_seconds() if ref else "")
            )
        for ref in rep.reference_only:
            rows.append((ref.t, rep.name, "reference", "", ref.value, "", ""))
    rows.sort(key=lambda r: r[0])
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["time", "inverter", "source", "branch", "value", "paired_value", "delay_s"])
        for row in rows:
            writer.writerow([row[0].astimezone().isoformat(timespec="seconds"), *row[1:]])


# --------------------------------------------------------------------- main


def _history(base: str, token: str, start: str, end: str, entities: list[str],
             attributes: bool) -> dict[str, list[dict]]:
    params = {
        "end_time": end,
        "filter_entity_id": ",".join(entities),
        "significant_changes_only": "0",
    }
    if not attributes:
        params["minimal_response"] = ""
        params["no_attributes"] = ""
    url = (
        f"{base.rstrip('/')}/api/history/period/{urllib.parse.quote(start)}?"
        f"{urllib.parse.urlencode(params)}"
    )
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}"})
    with urllib.request.urlopen(req, timeout=300) as resp:
        data = json.load(resp)
    return {series[0]["entity_id"]: series for series in data if series}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--url", required=True)
    parser.add_argument("--token-file", required=True)
    parser.add_argument("--mapping", required=True)
    parser.add_argument("--start", required=True)
    parser.add_argument("--end", required=True)
    parser.add_argument("--window", type=float, default=20.0, help="pairing window (s)")
    parser.add_argument("--tolerance", type=float, default=10.0, help="same value (W)")
    parser.add_argument("--noise", type=float, default=3.0, help="ignored limit change (W)")
    parser.add_argument("--csv", help="write every event to this CSV file")
    args = parser.parse_args()

    with open(args.token_file, encoding="utf-8") as fh:
        token = fh.read().strip()
    with open(args.mapping, encoding="utf-8") as fh:
        mapping = json.load(fh)

    sensor = mapping["decision_sensor"]
    limits = {name: inv["reference_limit"] for name, inv in mapping["inverters"].items()}
    ref_hist = _history(args.url, token, args.start, args.end, list(limits.values()), False)
    dec_hist = _history(args.url, token, args.start, args.end, [sensor], True).get(sensor, [])

    reports = []
    for name, entity in limits.items():
        rep = Report(name)
        rep.reference = reference_changes(ref_hist.get(entity, []), args.noise)
        rep.decisions, rep.rate_limited = decisions(dec_hist, name)
        match(rep, args.window, args.tolerance)
        reports.append(rep)
        print(summary(rep))
    if args.csv:
        write_csv(args.csv, reports)
        print(f"events written to {args.csv}")


if __name__ == "__main__":
    main()
