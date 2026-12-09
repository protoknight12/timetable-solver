"""Printed timetables draw lessons as solid blocks; a double lesson is one tall block."""

from types import SimpleNamespace

from app.routes.solve import lesson_spans
from tests.app.test_timetable_page import _solved

PERIODS = [SimpleNamespace(number=n) for n in range(1, 6)]


def _lesson(lesson_id):
    return {"lesson_id": lesson_id}


def test_a_lesson_repeated_in_consecutive_periods_is_one_block():
    double = _lesson(7)
    cells = {(1, 2): [double], (1, 3): [double], (1, 4): [_lesson(8)]}
    spans = lesson_spans(cells, [1], PERIODS)
    assert spans == {(1, 1): 1, (1, 2): 2, (1, 3): 0, (1, 4): 1, (1, 5): 1}


def test_cells_merge_only_when_they_hold_exactly_the_same_lessons():
    a, b = _lesson(1), _lesson(2)
    # groups: period 1 has both, period 2 only one of them -> no merge
    cells = {(1, 1): [a, b], (1, 2): [a], (1, 3): [a], (2, 1): [a], (2, 2): [b]}
    spans = lesson_spans(cells, [1, 2], PERIODS)
    assert spans[(1, 1)] == 1 and spans[(1, 2)] == 2 and spans[(1, 3)] == 0
    assert spans[(2, 1)] == 1 and spans[(2, 2)] == 1
    # empty periods never merge
    assert spans[(1, 4)] == 1 and spans[(1, 5)] == 1


def test_print_views_use_solid_blocks_and_merge_double_lessons(make_client, migrated):
    _solved("demo_school.json")
    client = make_client("viewer")
    pages = [client.get("/overview.pdf?print=1").text]
    for class_id in range(1, 13):
        pages.append(client.get(f"/timetable.pdf?class={class_id}&print=1").text)
    assert all('class="lesson subject-' in html for html in pages)
    # the demo school has double lessons: one block covers both periods
    assert any("rowspan=" in html for html in pages[1:])
    assert "colspan=" in pages[0].split("<tbody>", 1)[1]


def test_single_lesson_cells_carry_the_subject_colour():
    """Firefox does not stretch a block to the cell; the cell itself is coloured."""
    import re
    from pathlib import Path

    root = Path(__file__).resolve().parents[2] / "app"
    for name in ("timetable.html", "overview.html", "pdf.html", "pdf_overview.html"):
        html = (root / "templates" / "solve" / name).read_text("utf-8")
        assert 'here|length == 1 %} class="subject-{{ here[0].subject_id }}"' in html, name
    for css in ("css/app.css", "css/pdf.css"):
        text = (root / "static" / css).read_text("utf-8")
        assert not re.search(r"\.(lesson-stack|lessons) \{[^}]*(?<![-\w])height: 100%", text), css
