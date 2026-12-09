from checker import check
from tests.checker.helpers import con, course, lesson, part, school, solved, v

ONE = course(1, [1], part(1))  # 8А, teacher 1, subject 1


def run(constraint, courses, *lessons):
    return check(school(courses, [constraint]), solved(*lessons))


def test_teacher_available_days():
    c = con(7, "teacher_available_days", {"teacher_id": 1, "days": [2]})
    assert run(c, [ONE], lesson(1, 1, 2, 1)) == []
    assert run(c, [ONE], lesson(1, 1, 1, 1)) == [
        v("teacher_available_days", "teacher_unavailable_day",
          ("teacher", 1), ("course", 1), ("day", 1), cid=7)
    ]  # fmt: skip


def test_teacher_unavailable_slots():
    c = con(
        7,
        "teacher_unavailable_slots",
        {"teacher_id": 1, "slots": [{"day": 1, "period": 1}]},
    )
    assert run(c, [ONE], lesson(1, 1, 1, 2)) == []
    assert run(c, [ONE], lesson(1, 1, 1, 1)) == [
        v("teacher_unavailable_slots", "teacher_unavailable_slot",
          ("teacher", 1), ("course", 1), ("day", 1), ("period", 1), cid=7)
    ]  # fmt: skip


def test_room_type_required_for_subject_and_course():
    gym_part = course(1, [1], part(1, needs_room=True))
    for params in (
        {"subject_id": 1, "room_type": "lab"},
        {"course_id": 1, "room_type": "lab"},
    ):
        c = con(7, "room_type_required", params)
        assert run(c, [gym_part], lesson(1, 1, 1, 1, room=1)) == []
        assert run(c, [gym_part], lesson(1, 1, 1, 1, room=2)) == [
            v(
                "room_type_required",
                "room_type_not_met",
                ("course", 1),
                ("part", 1),
                cid=7,
            )
        ]


def test_max_lessons_per_day():
    c = con(7, "max_lessons_per_day", {"scope": {"class_id": 1}, "max": 1})
    two = [course(1, [1], part(1)), course(2, [1], part(2, teachers=(2,)))]
    assert run(c, two, lesson(1, 1, 1, 1), lesson(2, 2, 2, 1)) == []
    assert run(c, two, lesson(1, 1, 1, 1), lesson(2, 2, 1, 2)) == [
        v("max_lessons_per_day", "too_many_lessons", ("class", 1), ("day", 1), cid=7)
    ]


def test_max_lessons_counts_parallel_split_lessons_once():
    c = con(7, "max_lessons_per_day", {"scope": {"grade": 8}, "max": 1})
    split = [course(1, [1], part(1, [2], [1])), course(2, [1], part(2, [3], [2]))]
    assert run(c, split, lesson(1, 1, 1, 1), lesson(2, 2, 1, 1)) == []


def test_no_gaps():
    two = [course(1, [1], part(1)), course(2, [1], part(2, teachers=(2,)))]
    for scope in ("all", {"class_id": 1}, {"grade": 8}):
        c = con(7, "no_gaps", {"scope": scope})
        assert run(c, two, lesson(1, 1, 1, 1), lesson(2, 2, 1, 2)) == []
        assert run(c, two, lesson(1, 1, 1, 1), lesson(2, 2, 1, 3)) == [
            v("no_gaps", "gap_in_day", ("class", 1), ("day", 1), cid=7)
        ]


def test_fixed_slot():
    c = con(
        7, "fixed_slot", {"course_id": 1, "blocks": [{"day": 2, "start_period": 1}]}
    )
    assert run(c, [ONE], lesson(1, 1, 2, 1)) == []
    assert run(c, [ONE], lesson(1, 1, 1, 1)) == [
        v(
            "fixed_slot",
            "block_not_at_fixed_slot",
            ("course", 1),
            ("part", 1),
            ("block", 0),
            cid=7,
        )
    ]


def test_fixed_slot_follows_block_order():
    two = course(1, [2, 1], part(1))
    blocks = [{"day": 1, "start_period": 1}, {"day": 2, "start_period": 1}]
    c = con(7, "fixed_slot", {"course_id": 1, "blocks": blocks})
    assert run(c, [two], lesson(1, 1, 1, 1, 2), lesson(1, 1, 2, 1)) == []
    assert run(c, [two], lesson(1, 1, 1, 1, 2), lesson(1, 1, 2, 2)) == [
        v(
            "fixed_slot",
            "block_not_at_fixed_slot",
            ("course", 1),
            ("part", 1),
            ("block", 1),
            cid=7,
        )
    ]


def test_max_same_subject_per_day():
    two = [
        course(1, [1], part(1)),
        course(2, [1], part(2)),
        course(3, [1], part(3, subject=2)),
    ]
    c = con(
        7,
        "max_same_subject_per_day",
        {"scope": {"class_id": 1}, "subject_id": 1, "max": 1},
    )
    # day 1: subject 1 twice (periods 1, 2) and subject 2 once; day 2 is empty
    bad = (lesson(1, 1, 1, 1), lesson(2, 2, 1, 2), lesson(3, 3, 1, 3))
    assert run(c, two, *bad) == [
        v("max_same_subject_per_day", "too_many_same_subject",
          ("class", 1), ("subject", 1), ("day", 1), cid=7)
    ]  # fmt: skip
    ok = (lesson(1, 1, 1, 1), lesson(2, 2, 2, 1), lesson(3, 3, 1, 2))
    assert run(c, two, *ok) == []
    other = con(
        7,
        "max_same_subject_per_day",
        {"scope": {"grade": 8}, "subject_id": 2, "max": 1},
    )
    assert run(other, two, *bad) == []


def test_teacher_max_lessons_per_day():
    two = [course(1, [2], part(1)), course(2, [1], part(2, teachers=(2,)))]
    c = con(7, "teacher_max_lessons_per_day", {"teacher_id": 1, "max": 1})
    # a 2-period block counts 2; teacher 2's lesson is not teacher 1's
    assert run(c, two, lesson(1, 1, 1, 1, length=2), lesson(2, 2, 2, 1)) == [
        v("teacher_max_lessons_per_day", "teacher_too_many_lessons",
          ("teacher", 1), ("day", 1), cid=7)
    ]  # fmt: skip
    one = [course(1, [1], part(1))]
    assert run(c, one, lesson(1, 1, 1, 1)) == []


def test_soft_constraint_gives_a_soft_violation():
    c = con(
        7,
        "teacher_available_days",
        {"teacher_id": 1, "days": [2]},
        hard=False,
        weight=3,
    )
    got = run(c, [ONE], lesson(1, 1, 1, 1))
    assert [(x.hard, x.constraint_id) for x in got] == [(False, 7)]


def test_unknown_constraint_type_is_reported():
    c = con(9, "made_up_type", {})
    assert run(c, [ONE], lesson(1, 1, 1, 1)) == [
        v("unknown_constraint_type", "unknown_constraint_type", cid=9)
    ]


def test_malformed_params_are_reported():
    c = con(9, "teacher_available_days", {"teacher_id": 1})
    assert run(c, [ONE], lesson(1, 1, 1, 1)) == [
        v("teacher_available_days", "invalid_constraint_params", cid=9)
    ]


def split_run(constraint, a_periods, b_periods):
    """Groups 2 and 3 (one split) of class 1, one 1-period course per period."""
    cs, ls = [], []
    for cid, gid, ps in ((1, 2, a_periods), (2, 3, b_periods)):
        cs.append(course(cid, [1] * len(ps), part(cid, [gid], [cid])))
        ls += [lesson(cid, cid, 1, p) for p in ps]
    return check(school(cs, [constraint], periods=(1, 2, 3, 4)), solved(*ls))


def test_max_lessons_is_counted_per_student_combination():
    c = con(7, "max_lessons_per_day", {"scope": {"class_id": 1}, "max": 2})
    assert split_run(c, [1, 2], [3, 4]) == []  # 4 in the class, 2 for each student
    assert split_run(c, [1, 2, 3], [4]) == [
        v("max_lessons_per_day", "too_many_lessons", ("class", 1), ("day", 1), cid=7)
    ]


def test_no_gaps_is_counted_per_student_combination():
    c = con(7, "no_gaps", {"scope": {"class_id": 1}})
    # the class as a whole is busy in 1-4, but group 2's students have a gap
    assert split_run(c, [1, 4], [2, 3]) == [
        v("no_gaps", "gap_in_day", ("class", 1), ("day", 1), cid=7)
    ]
    assert split_run(c, [1, 2], [3, 4]) == []
    assert split_run(c, [2, 3], [1, 4]) == [  # free periods at the edges are no gap
        v("no_gaps", "gap_in_day", ("class", 1), ("day", 1), cid=7)
    ]
    assert split_run(c, [2, 3], [2, 3]) == []


def test_day_starts_first_period():
    two = [course(1, [1], part(1)), course(2, [1], part(2, teachers=(2,)))]
    for scope in ("all", {"class_id": 1}, {"grade": 8}):
        c = con(7, "day_starts_first_period", {"scope": scope})
        assert run(c, two, lesson(1, 1, 1, 1), lesson(2, 2, 1, 2)) == []
        assert run(c, two, lesson(1, 1, 1, 1), lesson(2, 2, 2, 1)) == []
        assert run(c, two, lesson(1, 1, 1, 2), lesson(2, 2, 1, 3)) == [
            v("day_starts_first_period", "day_starts_late", ("class", 1), ("day", 1),
              cid=7)
        ]  # fmt: skip


def test_day_starts_first_period_is_counted_per_student_combination():
    c = con(7, "day_starts_first_period", {"scope": {"class_id": 1}})
    assert split_run(c, [1, 2], [1, 3]) == []
    # the class has period 1, but group 3's students only start at period 2
    assert split_run(c, [1, 2], [2, 3]) == [
        v("day_starts_first_period", "day_starts_late", ("class", 1), ("day", 1), cid=7)
    ]


def test_periods_reserved_for_subjects():
    maths = course(1, [1], part(1))
    pe = course(2, [1], part(2, teachers=(2,), subject=2))
    c = con(7, "periods_reserved_for_subjects", {"periods": [3], "subject_ids": [2]})
    # PE may also use the other periods; maths may not use period 3.
    assert run(c, [maths, pe], lesson(1, 1, 1, 1), lesson(2, 2, 1, 2)) == []
    assert run(c, [maths, pe], lesson(1, 1, 1, 2), lesson(2, 2, 1, 3)) == []
    assert run(c, [maths, pe], lesson(1, 1, 1, 3), lesson(2, 2, 1, 1)) == [
        v("periods_reserved_for_subjects", "period_reserved_for_other_subjects",
          ("course", 1), ("part", 1), ("day", 1), ("period", 3), cid=7)
    ]  # fmt: skip


def test_periods_reserved_counts_each_period_of_a_block():
    maths = course(1, [2], part(1))
    c = con(7, "periods_reserved_for_subjects", {"periods": [2, 3], "subject_ids": [2]})
    assert len(run(c, [maths], lesson(1, 1, 1, 2, length=2))) == 2


# --- BE-19 ---------------------------------------------------------------------


def test_class_unavailable_slots_covers_split_groups_and_other_classes_are_free():
    c = con(
        7,
        "class_unavailable_slots",
        {"class_id": 1, "slots": [{"day": 1, "period": 1}]},
    )
    split = course(1, [1], part(1, groups=(2,)))  # a group of class 1
    other = course(2, [1], part(2, groups=(5,), teachers=(2,)))  # class 2
    assert run(c, [split, other], lesson(1, 1, 1, 2), lesson(2, 2, 1, 1)) == []
    assert run(c, [split, other], lesson(1, 1, 1, 1), lesson(2, 2, 1, 2)) == [
        v("class_unavailable_slots", "class_unavailable_slot",
          ("class", 1), ("course", 1), ("day", 1), ("period", 1), cid=7)
    ]  # fmt: skip


def test_subject_unavailable_slots_counts_every_period_of_a_block():
    c = con(
        7,
        "subject_unavailable_slots",
        {"subject_id": 1, "slots": [{"day": 1, "period": 2}]},
    )
    one = [course(1, [2], part(1))]
    assert run(c, one, lesson(1, 1, 2, 1, length=2)) == []
    assert run(c, one, lesson(1, 1, 1, 1, length=2)) == [
        v("subject_unavailable_slots", "subject_unavailable_slot",
          ("subject", 1), ("course", 1), ("day", 1), ("period", 2), cid=7)
    ]  # fmt: skip
    assert run(c, [course(1, [1], part(1, subject=2))], lesson(1, 1, 1, 2)) == []


def test_teacher_max_gaps():
    two = [course(1, [1], part(1)), course(2, [1], part(2))]
    c = con(7, "teacher_max_gaps", {"teacher_id": 1, "max": 1})
    day = lambda *ls: check(school(two, [c], periods=(1, 2, 3, 4)), solved(*ls))
    assert day(lesson(1, 1, 1, 1), lesson(2, 2, 1, 3)) == []  # 1 gap
    bad = day(lesson(1, 1, 1, 1), lesson(2, 2, 1, 4))  # 2 gaps
    assert bad == [
        v("teacher_max_gaps", "teacher_too_many_gaps",
          ("teacher", 1), ("day", 1), cid=7)
    ]  # fmt: skip
    # the same gap on two different days is two separate days of 1 gap: fine
    assert run(c, two, lesson(1, 1, 1, 1), lesson(2, 2, 2, 3)) == []


def test_teacher_min_lessons_per_day():
    two = [course(1, [1], part(1)), course(2, [1], part(2))]
    c = con(7, "teacher_min_lessons_per_day", {"teacher_id": 1, "min": 2})
    assert run(c, two, lesson(1, 1, 1, 1), lesson(2, 2, 1, 2)) == []
    assert run(c, two, lesson(1, 1, 1, 1), lesson(2, 2, 2, 1)) == [
        v("teacher_min_lessons_per_day", "teacher_too_few_lessons",
          ("teacher", 1), ("day", 1), cid=7),
        v("teacher_min_lessons_per_day", "teacher_too_few_lessons",
          ("teacher", 1), ("day", 2), cid=7),
    ]  # fmt: skip
    assert run(c, two[:1], lesson(1, 1, 1, 1)) != []  # a lone lesson is short
    assert run(c, [], *()) == []  # no lessons at all: nothing to check


def test_allowed_rooms():
    roomy = [course(1, [1], part(1, needs_room=True))]
    c = con(7, "allowed_rooms", {"class_id": 1, "room_ids": [2]})
    assert run(c, roomy, lesson(1, 1, 1, 1, room=2)) == []
    assert run(c, roomy, lesson(1, 1, 1, 1, room=1)) == [
        v("allowed_rooms", "room_not_allowed",
          ("course", 1), ("part", 1), ("room", 1), ("day", 1), cid=7)
    ]  # fmt: skip
    # every id given must match: teacher 2 does not teach this lesson
    other = con(7, "allowed_rooms", {"class_id": 1, "teacher_id": 2, "room_ids": [2]})
    assert run(other, roomy, lesson(1, 1, 1, 1, room=1)) == []
    # a class matches through a split group too; a lesson without a room is not judged
    split = [course(1, [1], part(1, groups=(2,), needs_room=True))]
    assert len(run(c, split, lesson(1, 1, 1, 1, room=1))) == 1
    assert run(c, [ONE], lesson(1, 1, 1, 1)) == []


def test_day_ends_by_period():
    c = con(
        7, "day_ends_by_period", {"scope": {"grade": 8}, "days": [1], "last_period": 2}
    )
    assert run(c, [ONE], lesson(1, 1, 1, 2)) == []
    assert run(c, [ONE], lesson(1, 1, 2, 3)) == []  # another day
    assert run(c, [ONE], lesson(1, 1, 1, 3)) == [
        v("day_ends_by_period", "lesson_after_last_period",
          ("course", 1), ("part", 1), ("day", 1), ("period", 3), cid=7)
    ]  # fmt: skip
    other_class = con(
        7,
        "day_ends_by_period",
        {"scope": {"class_id": 2}, "days": [1], "last_period": 2},
    )
    assert run(other_class, [ONE], lesson(1, 1, 1, 3)) == []


def test_teacher_max_days():
    two = [course(1, [1, 1], part(1))]
    c = con(7, "teacher_max_days", {"teacher_id": 1, "max_days": 1})
    assert run(c, two, lesson(1, 1, 1, 1), lesson(1, 1, 1, 2)) == []
    assert run(c, two, lesson(1, 1, 1, 1), lesson(1, 1, 2, 1)) == [
        v("teacher_max_days", "teacher_too_many_days", ("teacher", 1), cid=7)
    ]
    # A and B weeks are counted apart
    ab = [course(1, [1], part(1), week="A"), course(2, [1], part(2), week="B")]
    assert run(c, ab, lesson(1, 1, 1, 1), lesson(2, 2, 2, 1)) == []


def test_subject_position():
    pe = course(2, [1], part(2, teachers=(2,), subject=2))
    both = [ONE, pe]
    first = con(
        7, "subject_position", {"scope": "all", "subject_id": 2, "position": "first"}
    )
    last = con(
        7, "subject_position", {"scope": "all", "subject_id": 2, "position": "last"}
    )
    assert run(first, both, lesson(2, 2, 1, 1), lesson(1, 1, 1, 2)) == []
    broken = [v("subject_position", "subject_not_in_position",
                ("class", 1), ("subject", 2), ("day", 1), cid=7)]  # fmt: skip
    assert run(first, both, lesson(2, 2, 1, 2), lesson(1, 1, 1, 1)) == broken
    assert run(last, both, lesson(2, 2, 1, 2), lesson(1, 1, 1, 1)) == []
    assert run(last, both, lesson(2, 2, 1, 1), lesson(1, 1, 1, 2)) == broken
    # another day, or a day without the subject, is fine
    assert run(first, both, lesson(2, 2, 2, 3), lesson(1, 1, 1, 1)) == []
