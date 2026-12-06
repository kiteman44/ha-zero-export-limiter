"""Test oracle: executes the reference automation's templates with Jinja2.

Only what the reference automation uses is emulated: ``states()``,
``is_state()``, the ``float(default)`` and ``round`` filters and the
``is_number`` test, with Home Assistant semantics. Delays are not waited:
the state of the grid sensor after the confirmation delay is supplied by
the caller.
"""

from __future__ import annotations

import ast
import json
from pathlib import Path
from typing import Any

from jinja2 import Environment

REFERENCE = Path(__file__).parent / "fixtures" / "reference_automation.json"


def _float(value: Any, default: Any = None) -> Any:
    try:
        return float(value)
    except (TypeError, ValueError):
        if default is None:
            raise
        return default


def _round(value: Any, precision: int = 0) -> Any:
    value = round(float(value), precision)
    return int(value) if precision == 0 else value


def _is_number(value: Any) -> bool:
    try:
        f = float(value)
    except (TypeError, ValueError):
        return False
    return f == f and f not in (float("inf"), float("-inf"))


def _native(text: str) -> Any:
    text = text.strip()
    try:
        return ast.literal_eval(text)
    except (ValueError, SyntaxError):
        return text


class ReferenceAutomation:
    """Runs the actions of the reference automation on a state dict."""

    def __init__(self, path: Path = REFERENCE) -> None:
        self.config = json.loads(path.read_text(encoding="utf-8"))
        self.env = Environment()
        self.env.filters["float"] = _float
        self.env.filters["round"] = _round
        self.env.tests["is_number"] = _is_number
        self.env.filters["is_number"] = _is_number
        self._cache: dict[str, Any] = {}

    def _render(self, template: Any, ctx: dict[str, Any]) -> Any:
        if not isinstance(template, str):
            return template
        tpl = self._cache.get(template)
        if tpl is None:
            tpl = self._cache[template] = self.env.from_string(template)
        return _native(tpl.render(**ctx))

    def run(
        self, states: dict[str, str], grid_after_delay: str | None = None
    ) -> dict[str, float]:
        """Return {limit entity: value} for every number.set_value called.

        ``states`` is the state of every entity after the initial delay.
        ``grid_after_delay`` replaces the grid sensor state after the
        confirmation delay of the import branch (unchanged when None).
        """
        current = dict(states)
        ctx: dict[str, Any] = {}
        ctx["states"] = lambda e: current.get(e, "unknown")
        ctx["is_state"] = lambda e, v: current.get(e) == v
        for key, value in self.config["variables"].items():
            ctx[key] = self._render(value, ctx)
        sent: dict[str, float] = {}
        delays = 0

        def run_actions(actions: list[dict[str, Any]]) -> bool:
            nonlocal delays
            for action in actions:
                if "delay" in action:
                    delays += 1
                    if delays > 1 and grid_after_delay is not None:
                        current[ctx["shelly"]] = grid_after_delay
                elif "variables" in action:
                    for key, value in action["variables"].items():
                        ctx[key] = self._render(value, ctx)
                elif action.get("condition") == "template":
                    if not self._render(action["value_template"], ctx):
                        return False
                elif "choose" in action:
                    for option in action["choose"]:
                        if all(
                            self._render(c["value_template"], ctx)
                            for c in option["conditions"]
                        ):
                            run_actions(option["sequence"])
                            break
                elif "if" in action:
                    if all(self._render(c["value_template"], ctx) for c in action["if"]):
                        run_actions(action["then"])
                elif action.get("action") == "number.set_value":
                    entity = action["target"]["entity_id"]
                    sent[entity] = float(self._render(action["data"]["value"], ctx))
                else:
                    raise NotImplementedError(action)
            return True

        run_actions(self.config["actions"])
        return sent
