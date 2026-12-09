import os
import re
import sys
from pathlib import Path

import pytest
from sqlalchemy import select

from app import models as m
from app.models import db
from tests.app.test_timetable_page import _solved

try:
    import weasyprint
except (ImportError, OSError):
    weasyprint = None

# CI sets REQUIRE_PDF=1: a missing WeasyPrint there is a failure, never a silent skip.
if os.environ.get("REQUIRE_PDF"):
    assert weasyprint, "REQUIRE_PDF is set but weasyprint cannot be imported"

needs_pdf = pytest.mark.skipif(
    weasyprint is None, reason="WeasyPrint/GTK is not available on this machine"
)


@pytest.fixture
def rendered_html(monkeypatch):
    """The HTML each PDF is made from: PDF text is font-subset, so check names here."""
    seen = []
    if weasyprint:
        real = weasyprint.HTML

        def spy(*a, **kw):
            seen.append(kw["string"])
            return real(*a, **kw)

        monkeypatch.setattr(weasyprint, "HTML", spy)
    return seen


def _check(resp):
    assert resp.status_code == 200
    assert resp.mimetype == "application/pdf"
    assert resp.data.startswith(b"%PDF") and len(resp.data) > 2000


@needs_pdf
def test_every_pdf_route_returns_a_pdf_with_the_name(
    make_client, migrated, rendered_html
):
    _solved()
    klass = db.session.scalars(select(m.SchoolClass)).first()
    teacher = db.session.scalars(select(m.Teacher)).first()
    room = db.session.scalars(select(m.Room)).first()
    for role in ("admin", "viewer"):
        client = make_client(role)
        for url, name in (
            (f"/timetable.pdf?class={klass.id}", klass.name),
            (f"/timetable.pdf?teacher={teacher.id}", teacher.name),
            (f"/timetable.pdf?room={room.id}", room.name),
            ("/overview.pdf", klass.name),
        ):
            rendered_html.clear()
            _check(client.get(url))
            assert name in rendered_html[0], url
    assert "Понеделник" in rendered_html[0]


@needs_pdf
def test_pdf_without_timetable_redirects(make_client, migrated):
    r = make_client("viewer").get("/overview.pdf")
    assert r.status_code == 302 and "/timetable" in r.headers["Location"]


def test_pdf_requires_login(migrated):
    for url in ("/timetable.pdf", "/overview.pdf"):
        assert migrated.test_client().get(url).status_code == 302


def test_missing_weasyprint_falls_back_to_browser_print(
    make_client, migrated, monkeypatch
):
    """Windows without GTK (local run): the same layout, printed by the browser."""
    _solved()
    monkeypatch.setitem(sys.modules, "weasyprint", None)  # makes the import fail
    client = make_client("viewer")
    klass = db.session.scalars(select(m.SchoolClass)).first()
    for url, name in (
        (f"/timetable.pdf?class={klass.id}", klass.name),
        ("/overview.pdf", klass.name),
    ):
        resp = client.get(url)
        assert resp.status_code == 200 and resp.mimetype == "text/html"
        html = resp.get_data(as_text=True)
        assert "js/fit-page.js" in html and "Запази като PDF" in html
        assert "fit-page" in html
        assert '"DejaVu Sans"' in html  # pdf.css inlined, not HTML-escaped
        assert name in html
    overview = client.get("/overview.pdf").get_data(as_text=True)
    # A4: the week is split, Monday-Wednesday and Thursday-Friday
    assert "Понеделник–Сряда" in overview and "Четвъртък–Петък" in overview


NO_PAGE_MARGIN = re.compile(r"@page\s*\{[^}]*margin: 0;")


def test_browser_printing_leaves_out_the_page_address(
    make_client, migrated, monkeypatch, rendered_html
):
    """Chrome/Edge print the URL, title and date in the page margins unless there are
    none: both browser paths drop the page margin, the WeasyPrint PDF keeps it."""
    _solved()
    css = (Path(migrated.static_folder) / "css" / "app.css").read_text("utf-8")
    assert NO_PAGE_MARGIN.search(css)  # the "Печат" button on the pages
    client = make_client("viewer")
    if weasyprint:
        rendered_html.clear()
        client.get("/overview.pdf")
        assert not NO_PAGE_MARGIN.search(rendered_html[0])
    monkeypatch.setitem(sys.modules, "weasyprint", None)
    for url in ("/timetable.pdf", "/overview.pdf"):
        assert NO_PAGE_MARGIN.search(client.get(url).get_data(as_text=True))


def test_print_buttons_open_the_fitted_print_view(make_client, migrated):
    """ "Печат" always opens the browser print view (even with WeasyPrint), where
    fit-page.js shrinks each timetable to one A4 sheet."""
    _solved()
    client = make_client("viewer")
    page = client.get("/timetable").get_data(as_text=True)
    overview = client.get("/overview").get_data(as_text=True)
    for html, route in ((page, "/timetable.pdf?"), (overview, "/overview.pdf?")):
        link = re.search(
            r'href="([^"]+)"[^>]*><i class="bi bi-printer"></i> Печат', html
        )
        assert link and link[1].startswith(route) and "print=1" in link[1]
        resp = client.get(link[1].replace("&amp;", "&"))
        assert resp.mimetype == "text/html"
        printed = resp.get_data(as_text=True)
        assert "js/fit-page.js" in printed and "fit-page" in printed
    assert client.get("/static/js/fit-page.js").status_code == 200
