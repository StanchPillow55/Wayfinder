"""Typed commands take different routes: goal, project, memory, shop, and jobs.

The command box posts the words as a turn. These checks are that path.
"""

import pytest

pytest.importorskip("playwright", reason="playwright is not installed")

from wayfinder.gateway import parse
from wayfinder.models import Control
from wayfinder.orchestrator import create_session, handle_turn

FAQ = (
    "When is the library open",
    "How do I get a card",
    "How do I renew a book",
)


def _branch(label: str) -> Control:
    return Control(
        id="renew",
        label=label,
        rationale="test",
        capability="reader.explain",
        risk_class="read",
        semantic_target="stamp|activate:0",
        expected_postcondition={},
        preview="test",
    )


def _browser(target="faq"):
    view = create_session(target)
    if view["mode"] != "browser":
        pytest.skip("Chromium is not available")
    return view


def test_parser_splits_goal_project_shop_and_jobs_from_a_question_label():
    question = [_branch("How do I renew a book?")]
    assert parse("book a room", question).type == "set_goal"
    assert parse("goal book a room", question).type == "set_goal"
    assert parse("I want to book a room", question).type == "set_goal"
    project = parse("project book a room", question)
    assert project.type == "save_project"
    assert project.value == "book a room"
    continued = parse("continue book a room", question)
    assert continued.type == "continue_project"
    assert continued.value == "book a room"
    assert parse("continue to book room", []).value == "book room"
    assert parse("continue my room booking", []).value == "room booking"
    assert parse("shop", question).value == "shop"
    assert parse("show the shop", question).value == "shop"
    assert parse("jobs", question).value == "jobs"
    assert parse("show jobs", question).value == "jobs"
    assert parse("where was I", question).type == "where_was_i"
    assert parse("purple elephant", question).type == "unknown"


def test_book_a_room_goal_opens_the_form_and_not_the_faq_list():
    view = _browser("faq")
    for phrase in ("book a room", "goal book a room"):
        view = _browser("faq")
        result = handle_turn(view["session_id"], phrase)
        speech = result["speech"]
        assert result["target"] == "form", phrase
        assert "Reserve a meeting room" in result["page"]["title"]
        assert result["capability"] == "Goal"
        assert result["goal"]["text"] == "book a room"
        assert result["project"] is None
        assert speech.lower().startswith("goal:")
        assert "book a room" in speech.lower()
        assert "Inspect the fields" in speech or "Submit reservation" in speech
        for question in FAQ:
            assert question not in speech, phrase


def test_continue_restores_a_saved_project_onto_the_form():
    view = _browser("faq")
    sid = view["session_id"]
    missing = handle_turn(sid, "continue book a room")
    assert "no project" in missing["speech"].lower()
    assert "book a room" in missing["speech"].lower()
    assert missing["target"] == "faq"
    for question in FAQ:
        assert question not in missing["speech"]

    saved = handle_turn(sid, "project book a room")
    assert saved["capability"] == "Project"
    assert saved["project"] == "book a room"
    assert saved["goal"]["text"] == ""
    assert saved["speech"].startswith("Project:")
    assert "book a room" in saved["speech"].lower()
    for question in FAQ:
        assert question not in saved["speech"]

    continued = handle_turn(sid, "continue book a room")
    assert continued["speech"] != saved["speech"]
    assert continued["capability"] == "Project"
    assert continued["project"] == "book a room"
    assert continued["goal"]["text"] == "book a room"
    assert continued["target"] == "form"
    assert "Reserve a meeting room" in continued["page"]["title"]
    assert continued["speech"].startswith("Project:")
    assert "Continuing" in continued["speech"]
    assert "Inspect the fields" in continued["speech"] or "Submit reservation" in continued["speech"]
    for question in FAQ:
        assert question not in continued["speech"]


def test_shop_and_jobs_commands_open_those_mirrors():
    view = _browser("faq")
    sid = view["session_id"]
    shop = handle_turn(sid, "shop")
    assert shop["target"] == "shop"
    assert shop["capability"] == "Shop"
    assert "Access shop" in shop["page"]["title"]
    assert "browse" in shop["speech"].lower() or "compare" in shop["speech"].lower()
    for question in FAQ:
        assert question not in shop["speech"]

    shown = handle_turn(sid, "show the shop")
    assert shown["target"] == "shop"
    assert shown["capability"] == "Shop"
    assert shown["selected"]["line"].startswith("Commerce Agent selected (through Browser Navigator)")

    jobs = handle_turn(sid, "jobs")
    assert jobs["target"] == "jobs"
    assert jobs["capability"] == "Jobs"
    assert "jobs" in jobs["page"]["title"].lower()
    assert "browse" in jobs["speech"].lower() or "compare" in jobs["speech"].lower()
    for question in FAQ:
        assert question not in jobs["speech"]

    shown_jobs = handle_turn(sid, "show jobs")
    assert shown_jobs["target"] == "jobs"
    assert shown_jobs["capability"] == "Jobs"
    assert shown_jobs["selected"]["line"].startswith("Jobs Agent selected (through Browser Navigator)")


def test_where_was_i_uses_the_path_not_the_question_list():
    view = _browser("faq")
    sid = view["session_id"]
    where = handle_turn(sid, "where was I")
    assert "Path" in where["speech"]
    assert "Opened" in where["speech"]
    assert "Library" in where["speech"]
    assert where["target"] == "faq"
    for question in FAQ:
        assert question not in where["speech"]


def test_unknown_text_repeats_the_current_page_choices():
    view = _browser("faq")
    sid = view["session_id"]
    unknown = handle_turn(sid, "purple elephant")
    assert unknown["target"] == "faq"
    assert "did not understand" in unknown["speech"].lower()
    assert "purple elephant" in unknown["speech"].lower()
    assert "When is the library open" in unknown["speech"]

    shop = handle_turn(sid, "shop")
    missed = handle_turn(sid, "purple elephant")
    assert missed["target"] == "shop"
    assert "did not understand" in missed["speech"].lower()
    assert "When is the library open" not in missed["speech"]
    assert any(branch["label"] in missed["speech"] for branch in missed["branches"])
