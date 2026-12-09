"""FE-06: constraint form, status list and the confirmed-only rule."""

import pytest
from sqlalchemy import select

from app import models as m
from app.cli import load_school
from app.models import db
from app.solver_input import build_solver_input
from tools.seed_to_contract import SEED, load_seed


@pytest.fixture
def admin(make_client):
    load_school(load_seed(SEED.parent / "tiny_school.json"))
    db.session.commit()
    return make_client("admin")


def _first(model):
    return db.session.scalars(select(model).order_by(model.id)).first()


def _add(status="proposed", **kw):
    c = m.Constraint(
        type="no_gaps", params={"scope": "all"}, hard=True, status=status, **kw
    )
    db.session.add(c)
    db.session.commit()
    return c


def test_only_confirmed_constraints_reach_the_solver(admin):
    ids = {s: _add(s).id for s in ("proposed", "confirmed", "rejected")}
    got = [k.id for k in build_solver_input(db.session).constraints]
    assert got == [ids["confirmed"]]


def test_every_type_can_be_added_by_hand(admin):
    teacher, course = _first(m.Teacher), _first(m.Course)
    subject, school_class = _first(m.Subject), _first(m.SchoolClass)
    forms = {
        "teacher_available_days": {"teacher": teacher.id, "days": ["1", "2"]},
        "teacher_unavailable_slots": {"teacher": teacher.id, "slots": "1:1, 2:2"},
        "room_type_required": {"subject_id": subject.id, "room_type": "lab"},
        "max_lessons_per_day": {"scope": f"class:{school_class.id}", "max": "6"},
        "no_gaps": {"scope": "all"},
        "max_same_subject_per_day": {
            "scope": f"class:{school_class.id}",
            "subject_id": subject.id,
            "max": "2",
        },
        "teacher_max_lessons_per_day": {"teacher": teacher.id, "max": "6"},
        "day_starts_first_period": {"scope": "all"},
        "periods_reserved_for_subjects": {
            "periods": ["1"],
            "subject_ids": [subject.id],
        },
        "class_unavailable_slots": {"class_id": school_class.id, "slots": "1:1, 2:2"},
        "subject_unavailable_slots": {"subject_id": subject.id, "slots": "1:1"},
        "teacher_max_gaps": {"teacher": teacher.id, "max": "0"},
        "teacher_min_lessons_per_day": {"teacher": teacher.id, "min": "2"},
        "allowed_rooms": {
            "class_id": school_class.id,
            "subject_id": subject.id,
            "room_ids": [_first(m.Room).id],
        },
        "day_ends_by_period": {
            "scope": "all",
            "days": ["5"],
            "last_period": db.session.scalars(select(m.Period.number)).first(),
        },
        "teacher_max_days": {"teacher": teacher.id, "max_days": "3"},
        "subject_position": {
            "scope": "all",
            "subject_id": subject.id,
            "position": "last",
        },
        "fixed_slot": {
            "course_id": course.id,
            "blocks": ", ".join(f"{i}:1" for i, _ in enumerate(course.block_sizes, 1)),
        },
    }
    for kind, data in forms.items():
        r = admin.post(f"/constraints/new/{kind}", data={"hard": "y", **data})
        assert r.status_code == 302, (kind, r.get_data(as_text=True)[-2000:])
    rows = db.session.scalars(select(m.Constraint)).all()
    assert {c.type for c in rows} == set(forms)
    assert {c.status for c in rows} == {"confirmed"}
    assert build_solver_input(db.session).problems() == []


def test_invalid_input_is_refused(admin):
    teacher = _first(m.Teacher)
    # soft without weight, day outside the school week, unknown reference
    for data in (
        {"teacher": teacher.id, "days": ["1"]},
        {"teacher": teacher.id, "days": ["9"], "hard": "y"},
        {"teacher": 9999, "days": ["1"], "hard": "y"},
    ):
        r = admin.post("/constraints/new/teacher_available_days", data=data)
        assert r.status_code == 200
    r = admin.post(
        "/constraints/new/fixed_slot",
        data={
            "course_id": _first(m.Course).id,
            "blocks": "1:1,1:1,1:1,1:1",
            "hard": "y",
        },
    )
    assert "не съответства на данните" in r.get_data(as_text=True)
    assert db.session.scalars(select(m.Constraint)).all() == []
    assert admin.get("/constraints/new/nope").status_code == 404


def test_allowed_rooms_needs_a_teacher_class_or_subject(admin):
    r = admin.post(
        "/constraints/new/allowed_rooms",
        data={"room_ids": [_first(m.Room).id], "hard": "y"},
    )
    assert "Изберете учител, клас или предмет" in r.get_data(as_text=True)
    assert db.session.scalars(select(m.Constraint)).all() == []


def test_new_types_read_well_in_the_list(admin):
    teacher, room = _first(m.Teacher), _first(m.Room)
    for type_, params in (
        ("allowed_rooms", {"teacher_id": teacher.id, "room_ids": [room.id]}),
        ("day_ends_by_period", {"scope": "all", "days": [5], "last_period": 6}),
        ("teacher_max_days", {"teacher_id": teacher.id, "max_days": 3}),
    ):
        db.session.add(m.Constraint(type=type_, params=params, hard=True))
    db.session.commit()
    html = admin.get("/constraints/").get_data(as_text=True)
    assert f"{teacher.name}: само в {room.name}" in html
    assert "Всички класове: в петък последен час е 6." in html
    assert f"{teacher.name}: най-много 3 работни дни в седмицата" in html


def test_soft_constraint_keeps_its_weight(admin):
    admin.post("/constraints/new/no_gaps", data={"scope": "all", "weight": "3"})
    c = _first(m.Constraint)
    assert (c.hard, c.weight) == (False, 3)


def test_confirm_reject_delete_via_htmx(admin):
    c = _add(original_text="Господин Иванов не работи в петък")
    hx = {"HX-Request": "true"}
    html = admin.get("/constraints/").get_data(as_text=True)
    assert "Господин Иванов не работи в петък" in html and "Предложено" in html

    r = admin.post(
        f"/constraints/{c.id}/status", data={"status": "confirmed"}, headers=hx
    )
    assert "Потвърдено" in r.get_data(as_text=True) and "<html" not in r.get_data(
        as_text=True
    )
    assert db.session.get(m.Constraint, c.id).status == "confirmed"
    admin.post(f"/constraints/{c.id}/status", data={"status": "rejected"}, headers=hx)
    db.session.expire_all()
    assert db.session.get(m.Constraint, c.id).status == "rejected"
    assert (
        admin.post(f"/constraints/{c.id}/status", data={"status": "x"}).status_code
        == 400
    )

    assert admin.post(f"/constraints/{c.id}/delete", headers=hx).get_data() == b""
    assert db.session.get(m.Constraint, c.id) is None


def test_plain_post_redirects_without_htmx(admin):
    c = _add()
    r = admin.post(f"/constraints/{c.id}/status", data={"status": "confirmed"})
    assert r.status_code == 302 and r.headers["Location"].endswith("/constraints/")


def test_viewer_reads_but_cannot_change(make_client, admin):
    c = _add()
    viewer = make_client("viewer")
    html = viewer.get("/constraints/").get_data(as_text=True)
    assert "Потвърди" not in html and "Добави" not in html
    assert (
        viewer.post(
            f"/constraints/{c.id}/status", data={"status": "confirmed"}
        ).status_code
        == 403
    )
    assert make_client().get("/constraints/").status_code == 302


def test_malformed_params_do_not_break_the_list(admin):
    db.session.add(m.Constraint(type="fixed_slot", params={"oops": 1}, hard=True))
    db.session.commit()
    assert admin.get("/constraints/").status_code == 200


def _box(client, app, enabled):
    app.config["LLM_ENABLED"] = enabled
    return b'name="text"' in client.get("/constraints/").data


def test_request_box_only_for_admin_when_llm_on(admin, make_client, migrated):
    assert _box(admin, migrated, True)
    assert not _box(admin, migrated, False)
    assert not _box(make_client("viewer"), migrated, True)


def test_page_post_lands_ai_rows_as_proposed(admin, migrated, monkeypatch):
    from app import llm

    migrated.config.update(LLM_ENABLED=True)
    c = m.Constraint(
        type="no_gaps",
        params={"scope": "all"},
        hard=True,
        status="proposed",
        source="llm",
        original_text="без прозорци",
    )

    def fake(text):
        db.session.add(c)
        db.session.commit()
        return [c], []

    monkeypatch.setattr(llm, "propose_constraints", fake)
    html = admin.post(
        "/constraints/propose", data={"text": "без прозорци"}, follow_redirects=True
    ).get_data(as_text=True)
    assert "Предложено" in html and "ИИ" in html and "без прозорци" in html


def test_room_type_required_uses_the_fixed_room_type_list(admin):
    """BE-20 integration: the room type is a dropdown of the fixed list, not free text."""
    page = admin.get("/constraints/new/room_type_required").get_data(as_text=True)
    assert '<select class="form-select' in page and 'name="room_type"' in page
    assert "Лаборатория / STEM кабинет" in page and 'list="room-types"' not in page

    subject = _first(m.Subject)
    before = db.session.query(m.Constraint).count()
    resp = admin.post(
        "/constraints/new/room_type_required",
        data={
            "hard": "y",
            "subject_id": subject.id,
            "room_type": "кабинет по рисуване",
        },
    )
    assert resp.status_code == 200  # re-rendered with an error, nothing saved
    assert db.session.query(m.Constraint).count() == before

    admin.post(
        "/constraints/new/room_type_required",
        data={"hard": "y", "subject_id": subject.id, "room_type": "lab"},
    )
    saved = db.session.scalars(select(m.Constraint).order_by(m.Constraint.id)).all()[-1]
    assert saved.params["room_type"] == "lab"
    listing = admin.get("/constraints/").get_data(as_text=True)
    assert "стая от тип „Лаборатория / STEM кабинет“" in listing


def test_list_groups_rows_by_type(admin):
    _add("proposed"), _add("proposed"), _add("rejected")
    db.session.add(
        m.Constraint(
            type="day_starts_first_period",
            params={"scope": "all"},
            hard=True,
            status="confirmed",
        )
    )
    db.session.commit()
    html = admin.get("/constraints/").get_data(as_text=True)
    assert html.count('<details class="constraint-group') == 2
    # the group with proposals comes first and is open; the confirmed-only one is folded
    assert html.index('id="group-no_gaps" open') < html.index(
        'id="group-day_starts_first_period"'
    )
    assert 'id="group-day_starts_first_period" open' not in html
    assert "Предложено: 2" in html and "Отхвърлено: 1" in html


def test_bulk_status_changes_only_proposed_rows_of_that_type(admin):
    a, b, rej = _add("proposed"), _add("proposed"), _add("rejected")
    r = admin.post(
        "/constraints/bulk-status",
        data={"type": "no_gaps", "status": "confirmed"},
        follow_redirects=True,
    )
    assert r.status_code == 200
    got = {c.id: c.status for c in db.session.scalars(select(m.Constraint))}
    assert got[a.id] == got[b.id] == "confirmed"
    assert got[rej.id] == "rejected"
    assert (
        admin.post(
            "/constraints/bulk-status", data={"type": "x", "status": "confirmed"}
        ).status_code
        == 400
    )


def test_subject_position_reads_well_in_the_list(admin):
    subject = _first(m.Subject)
    db.session.add(
        m.Constraint(
            type="subject_position",
            params={"scope": "all", "subject_id": subject.id, "position": "last"},
            hard=True,
            status="confirmed",
        )
    )
    db.session.commit()
    html = admin.get("/constraints/").get_data(as_text=True)
    assert f"{subject.name} е последен час за деня" in html
    assert "Предмет: първи или последен час" in html
