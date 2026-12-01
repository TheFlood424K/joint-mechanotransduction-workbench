"""Project lifespan timeline for the BIOL-240 honors project.

Pure record of the project's milestones, from the contract submission
in September 2026 through the extended submission deadline of
Wednesday, December 9, 2026, plus helpers that place each milestone
relative to a reference date. No I/O: callers pass the date in.
"""

from __future__ import annotations

from datetime import date

DEADLINE = date(2026, 12, 9)

MILESTONES: list[dict] = [
    {
        "date": date(2026, 9, 11),
        "title": "Honors contract submitted",
        "detail": "Contract 11205, Brinson Honors College",
    },
    {
        "date": date(2026, 9, 13),
        "title": "Approved by Professor Eckardt",
        "detail": "BIOL-240 instructor approval",
    },
    {
        "date": date(2026, 9, 16),
        "title": "Approved by Brinson Honors College",
        "detail": "Contract fully approved",
    },
    {
        "date": date(2026, 11, 30),
        "title": "Workbench honors package ready",
        "detail": "PRISMA seeded with verified PubMed counts; GEO verified on GSE55235",
    },
    {
        "date": date(2026, 12, 1),
        "title": "Block 2: GEO2R + pathway figures",
        "detail": "Dataset GSE55235; extension to Dec 9 granted today",
    },
    {
        "date": date(2026, 12, 2),
        "title": "Block 3: Write the paper draft",
        "detail": "1:00-6:00pm block",
    },
    {
        "date": date(2026, 12, 7),
        "title": "Block 4: Revise + finalize",
        "detail": "4:00-7:00pm block; moved for the extension",
    },
    {
        "date": date(2026, 12, 9),
        "title": "Deadline: final check + submit",
        "detail": (
            "Extended from Dec 4, 2026 by Professor Eckardt; "
            "submit 3:00-5:00pm, after the MATH-146 final"
        ),
    },
]


def _status(milestone_date: date, today: date) -> str:
    if milestone_date < today:
        return "done"
    if milestone_date == today:
        return "today"
    return "upcoming"


def project_timeline(today: date) -> list[dict]:
    """Return the milestones in order, each annotated for ``today``.

    Each returned dict carries the milestone's ``date``, ``title`` and
    ``detail``, plus ``status`` ("done", "today" or "upcoming") and
    ``days_from_today`` (signed: negative for past milestones).
    """
    timeline: list[dict] = []
    for milestone in MILESTONES:
        entry = dict(milestone)
        entry["status"] = _status(milestone["date"], today)
        entry["days_from_today"] = (milestone["date"] - today).days
        timeline.append(entry)
    return timeline


def days_to_deadline(today: date) -> int:
    """Signed days from ``today`` to the Dec 9, 2026 deadline."""
    return (DEADLINE - today).days
