"""Settings an admin can change in the app, kept in instance/settings.json.

A file rather than a table: no migration, and the app runs on one machine. A value
saved here wins over the environment variable of the same name.
"""

import json
import os

from flask import current_app

SOLVER_LIMIT_MIN_S, SOLVER_LIMIT_MAX_S = 10, 3600


def _file() -> str:
    return current_app.config.get("SETTINGS_FILE") or os.path.join(
        current_app.instance_path, "settings.json"
    )


def _load() -> dict:
    try:
        with open(_file(), encoding="utf-8") as fh:
            data = json.load(fh)
        return data if isinstance(data, dict) else {}
    except (FileNotFoundError, ValueError):
        return {}


def solver_time_limit() -> int:
    value = _load().get("solver_time_limit_s")
    if isinstance(value, int) and SOLVER_LIMIT_MIN_S <= value <= SOLVER_LIMIT_MAX_S:
        return value
    return current_app.config["SOLVER_TIME_LIMIT_S"]


def set_solver_time_limit(seconds: int) -> None:
    data = _load()
    data["solver_time_limit_s"] = seconds
    os.makedirs(os.path.dirname(_file()), exist_ok=True)
    with open(_file(), "w", encoding="utf-8") as fh:
        json.dump(data, fh)
