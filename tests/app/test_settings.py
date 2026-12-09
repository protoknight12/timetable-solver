"""Admin settings page: the solver time limit."""

import pytest
from sqlalchemy import select

from app import models as m
from app import settings
from app.models import db
from app.routes import solve


@pytest.fixture
def admin(make_client, migrated, tmp_path):
    migrated.config["SETTINGS_FILE"] = str(tmp_path / "settings.json")
    return make_client("admin")


def test_default_is_the_config_value(admin, migrated):
    assert migrated.config["SOLVER_TIME_LIMIT_S"] == 120
    assert settings.solver_time_limit() == 120
    assert 'value="120"' in admin.get("/admin/settings/").get_data(as_text=True)


def test_saved_value_wins_and_bad_values_are_refused(admin):
    r = admin.post(
        "/admin/settings/", data={"solver_time_limit_s": "300"}, follow_redirects=True
    )
    assert "300 секунди" in r.get_data(as_text=True)
    assert settings.solver_time_limit() == 300
    for bad in ("5", "99999", "abc", ""):
        r = admin.post("/admin/settings/", data={"solver_time_limit_s": bad})
        assert "Въведете цяло число" in r.get_data(as_text=True)
    assert settings.solver_time_limit() == 300


def test_viewer_cannot_open_settings(make_client, admin):
    assert make_client("viewer").get("/admin/settings/").status_code in (302, 403)


def test_new_job_uses_the_saved_limit(admin, monkeypatch):
    monkeypatch.setattr(solve, "_enqueue", lambda job_id, timeout: None)
    settings.set_solver_time_limit(240)
    admin.post("/solve")
    job = db.session.scalars(select(m.SolveJob)).one()
    assert job.time_limit_s == 240
