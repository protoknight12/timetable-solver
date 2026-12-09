"""Settings for a local install: SQLite file, solver in the web process, no Redis."""

from sqlalchemy import text

from app import create_app
from app.models import db


def test_sqlite_file_uses_wal_and_foreign_keys(tmp_path):
    app = create_app({"SQLALCHEMY_DATABASE_URI": f"sqlite:///{tmp_path / 'local.db'}"})
    with app.app_context():
        pragma = db.session.execute
        assert pragma(text("PRAGMA journal_mode")).scalar() == "wal"
        assert pragma(text("PRAGMA foreign_keys")).scalar() == 1
        assert pragma(text("PRAGMA synchronous")).scalar() == 1  # NORMAL
        db.engine.dispose()


def test_inline_solving_keeps_rate_limits_in_memory(monkeypatch):
    # A REDIS_URL left over in .env must not make every request try Redis.
    monkeypatch.setenv("REDIS_URL", "redis://localhost:6379/0")
    monkeypatch.setenv("SOLVE_INLINE", "true")
    app = create_app()
    assert app.config["SOLVE_INLINE"] is True
    assert app.config["RATELIMIT_STORAGE_URI"] == "memory://"
    assert app.config["TEMPLATES_AUTO_RELOAD"] is True


def test_server_mode_keeps_redis_for_rate_limits(monkeypatch):
    monkeypatch.setenv("REDIS_URL", "redis://redis:6379/0")
    monkeypatch.delenv("SOLVE_INLINE", raising=False)
    app = create_app()
    assert app.config["RATELIMIT_STORAGE_URI"] == "redis://redis:6379/0"
