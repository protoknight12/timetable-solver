"""Pages that show the whole school must not query once per class or per row.

On the example school (27 classes) the overview ran 275 queries and took ~1.5 s,
the Excel export ~545 and the course list ~1,000. A fixed bound catches an N+1
coming back: the demo school has 12 classes and 156 curriculum rows.
"""

from contextlib import contextmanager

import pytest
from sqlalchemy import event

from app.models import db
from tests.app.test_timetable_page import _solved

MAX_QUERIES = 30  # well under one query per class or per course


@contextmanager
def count_queries():
    seen = []

    def on_execute(*_args, **_kwargs):
        seen.append(1)

    event.listen(db.engine, "before_cursor_execute", on_execute)
    try:
        yield seen
    finally:
        event.remove(db.engine, "before_cursor_execute", on_execute)


@pytest.mark.parametrize(
    "path",
    ["/overview", "/timetable.xlsx", "/data/courses/", "/data/import/export.xlsx"],
)
def test_school_wide_pages_use_a_bounded_number_of_queries(
    make_client, migrated, path
):
    _solved("demo_school.json")
    client = make_client("admin")
    with count_queries() as seen:
        assert client.get(path).status_code == 200
    assert len(seen) <= MAX_QUERIES, f"{path}: {len(seen)} queries"
