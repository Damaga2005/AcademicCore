# SPDX-License-Identifier: MIT
"""La página de asignaturas y el renombrado del área learn."""


def test_learn_area_is_renamed():
    from academic_core.ui import routes
    assert ("learn", "Asignaturas") in routes.AREAS
    assert ("learn", "Aprender") not in routes.AREAS
    assert routes.area_label("learn") == "Asignaturas"


def test_subjects_route_is_the_landing_page_of_the_area():
    from academic_core.ui import routes
    route = routes.resolve("learn/subjects")
    assert route is not None
    assert (route.area, route.label, route.target) == ("learn", "Asignaturas", "subjects")
    assert routes.area_default("learn").id == "learn/subjects"
    assert routes.resolve("subjects").id == "learn/subjects"
    assert "learn/subjects" in [r.id for r in routes.sections("learn")]


def test_existing_learn_routes_are_unchanged():
    from academic_core.ui import routes
    ids = {r.id for r in routes.ROUTES}
    for rid in ("learn/subject/summary", "learn/subject/activities", "learn/subject/grades",
                "learn/subject/planning", "learn/mastery", "learn/library", "learn/documents",
                "learn/math", "learn/physics"):
        assert rid in ids
