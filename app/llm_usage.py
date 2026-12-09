"""Token use of the LLM calls, kept in a JSON-lines file next to the database.

Temporary admin aid (see routes/llm_usage.py). A plain file, not a table, so it needs
no migration and can be deleted with the page. Anthropic has no API that reports the
credit left on a normal API key, so the page subtracts our own estimated cost from a
balance the admin types in after checking the Console.
"""

import json
import os
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

from flask import current_app

# USD per million tokens: input, output, cache read, 5-minute cache write.
# Assumption: list prices as of 12.2026; the Console bill is the real number.
PRICES = {
    "claude-sonnet-5-5": (2.0, 10.0, 0.10, 2.50),
    "claude-opus-5-5": (4.0, 20.0, 0.20, 5.0),
    "claude-haiku-5-5": (0.10, 0.50, 0.01, 0.125),
    "claude-fable-5-2": (8.0, 40.0, 0.20, 10.0),
}
FIELDS = (
    "input_tokens",
    "output_tokens",
    "cache_read_input_tokens",
    "cache_creation_input_tokens",
)


def _path(name: str) -> str:
    return os.path.join(current_app.instance_path, name)


def usage_file() -> str:
    return current_app.config.get("LLM_USAGE_FILE") or _path("llm_usage.jsonl")


def budget_file() -> str:
    return current_app.config.get("LLM_BUDGET_FILE") or _path("llm_budget.json")


def record(model: str, usage) -> None:
    """Append one call. Never fails the request: usage is a nice-to-have."""
    if usage is None:
        return
    row = {"at": datetime.now(UTC).isoformat(), "model": model}
    for f in FIELDS:
        row[f] = int(getattr(usage, f, 0) or 0)
    try:
        os.makedirs(os.path.dirname(usage_file()), exist_ok=True)
        with open(usage_file(), "a", encoding="utf-8") as fh:
            fh.write(json.dumps(row) + "\n")
    except OSError:
        current_app.logger.exception("could not record LLM usage")


def cost(row: dict) -> float | None:
    p = PRICES.get(row.get("model"))
    if p is None:
        return None
    tokens = [row.get(f, 0) for f in FIELDS]
    return sum(t * price for t, price in zip(tokens, p, strict=True)) / 1_000_000


@dataclass
class Totals:
    calls: int = 0
    tokens: dict = field(default_factory=lambda: dict.fromkeys(FIELDS, 0))
    cost: float = 0.0
    unpriced: int = 0  # calls on a model missing from PRICES

    def add(self, row: dict) -> None:
        self.calls += 1
        for f in FIELDS:
            self.tokens[f] += row.get(f, 0)
        c = cost(row)
        if c is None:
            self.unpriced += 1
        else:
            self.cost += c


def rows() -> list[dict]:
    try:
        with open(usage_file(), encoding="utf-8") as fh:
            out = []
            for line in fh:
                try:
                    out.append(json.loads(line))
                except ValueError:
                    continue  # a half-written line
            return out
    except FileNotFoundError:
        return []


def budget() -> dict | None:
    try:
        with open(budget_file(), encoding="utf-8") as fh:
            return json.load(fh)
    except (FileNotFoundError, ValueError):
        return None


def set_budget(balance: float) -> None:
    os.makedirs(os.path.dirname(budget_file()), exist_ok=True)
    with open(budget_file(), "w", encoding="utf-8") as fh:
        json.dump({"balance": balance, "at": datetime.now(UTC).isoformat()}, fh)


def summary(now: datetime | None = None) -> dict:
    now = now or datetime.now(UTC)
    day = now.replace(hour=0, minute=0, second=0, microsecond=0)
    spans = {"today": day, "month": now - timedelta(days=30), "all": None}
    totals = {k: Totals() for k in spans}
    b = budget()
    since_budget = Totals()
    for row in rows():
        at = datetime.fromisoformat(row["at"])
        for k, start in spans.items():
            if start is None or at >= start:
                totals[k].add(row)
        if b and at >= datetime.fromisoformat(b["at"]):
            since_budget.add(row)
    left = None if b is None else b["balance"] - since_budget.cost
    return {"totals": totals, "budget": b, "since_budget": since_budget, "left": left}
