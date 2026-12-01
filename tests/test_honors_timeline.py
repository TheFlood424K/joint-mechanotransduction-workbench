"""Offline unit tests for the honors project timeline (no network access)."""

from __future__ import annotations

from datetime import date

from mechanotransduction_workbench.honors.timeline import (
    DEADLINE,
    MILESTONES,
    days_to_deadline,
    project_timeline,
)

# ---------------------------------------------------------------------------
# Timeline
# ---------------------------------------------------------------------------


def test_milestones_count_and_chronological_order():
    assert len(MILESTONES) == 8
    dates = [m["date"] for m in MILESTONES]
    assert dates == sorted(dates)
    assert len(set(dates)) == len(dates)


def test_deadline_is_the_extended_date():
    assert DEADLINE == date(2026, 12, 9)
    assert MILESTONES[-1]["date"] == DEADLINE
    assert "Extended from Dec 4, 2026" in MILESTONES[-1]["detail"]


def test_timeline_statuses_on_dec_1():
    timeline = project_timeline(date(2026, 12, 1))
    assert len(timeline) == 8
    by_title = {m["title"]: m for m in timeline}

    # September approvals and the Nov 30 workbench milestone are done
    assert by_title["Honors contract submitted"]["status"] == "done"
    assert by_title["Approved by Professor Eckardt"]["status"] == "done"
    assert by_title["Approved by Brinson Honors College"]["status"] == "done"
    assert by_title["Workbench honors package ready"]["status"] == "done"

    # Dec 1 itself is "today"; everything after is upcoming
    assert by_title["Block 2: GEO2R + pathway figures"]["status"] == "today"
    assert by_title["Block 3: Write the paper draft"]["status"] == "upcoming"
    assert by_title["Block 4: Revise + finalize"]["status"] == "upcoming"
    assert by_title["Deadline: final check + submit"]["status"] == "upcoming"


def test_timeline_days_from_today_on_dec_1():
    timeline = project_timeline(date(2026, 12, 1))
    by_title = {m["title"]: m for m in timeline}
    assert by_title["Block 2: GEO2R + pathway figures"]["days_from_today"] == 0
    assert by_title["Deadline: final check + submit"]["days_from_today"] == 8
    assert by_title["Honors contract submitted"]["days_from_today"] == -81


def test_days_to_deadline():
    assert days_to_deadline(date(2026, 12, 1)) == 8
    assert days_to_deadline(date(2026, 12, 9)) == 0
    assert days_to_deadline(date(2026, 12, 10)) == -1
