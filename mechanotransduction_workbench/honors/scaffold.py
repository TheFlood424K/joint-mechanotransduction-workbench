"""APA paper scaffold for the BIOL-240 honors paper.

Outline only: headings, per-section word targets, figure/table slots, and
one-line prompts. No prose is drafted here -- the analysis choices,
argument, and words of the paper are the author's own.
"""

from __future__ import annotations

from typing import Optional


def paper_scaffold() -> dict:
    """Return the paper outline as structured data.

    Body sections (Introduction through Conclusion) carry word targets
    summing to ~1,600-1,900 words, matching an 8-10 page APA paper once
    the title page, abstract, figures, and references are included.
    """
    sections = [
        {
            "name": "Title page",
            "word_target": 0,
            "counts_toward_body": False,
            "prompt": "Title, author, affiliation (WCU / BIOL-240), course, instructor, date.",
            "subsections": [],
            "figure_slots": [],
        },
        {
            "name": "Abstract",
            "word_target": 200,
            "counts_toward_body": False,
            "prompt": "One paragraph: question, methods in brief, headline result, conclusion.",
            "subsections": [],
            "figure_slots": [],
        },
        {
            "name": "Introduction",
            "word_target": 350,
            "counts_toward_body": True,
            "prompt": "Weather-and-joint-pain background; the magnitude problem; mechanotransduction as the candidate mechanism; study aim.",
            "subsections": [],
            "figure_slots": [],
        },
        {
            "name": "Methods",
            "word_target": 300,
            "counts_toward_body": True,
            "prompt": "How the review and the computational analysis were done, in reproducible detail.",
            "subsections": [
                {
                    "name": "Systematic literature review (PRISMA 2020)",
                    "prompt": "Databases, search strings, dates run, screening stages, inclusion/exclusion criteria.",
                },
                {
                    "name": "Gene expression analysis (GEO)",
                    "prompt": "Dataset and platform, sample groups, log2(x+1) transform, cytokine extraction.",
                },
                {
                    "name": "Pathway analysis (STRING and Enrichr)",
                    "prompt": "Gene list, STRING network settings, Enrichr libraries, thresholds.",
                },
            ],
            "figure_slots": [],
        },
        {
            "name": "Results",
            "word_target": 400,
            "counts_toward_body": True,
            "prompt": "Report each artifact in turn: what the flow, table, network, and enrichment show.",
            "subsections": [],
            "figure_slots": [
                "Figure 1: PRISMA 2020 flow diagram",
                "Table 1: Cytokine expression by group (IL1B, IL6, TNF)",
                "Figure 2: STRING protein-protein interaction network",
                "Table 2: Enrichr enrichment results (top terms)",
            ],
        },
        {
            "name": "Discussion",
            "word_target": 500,
            "counts_toward_body": True,
            "prompt": "Interpret the magnitude argument against the expression and pathway evidence; limitations; alternative explanations.",
            "subsections": [],
            "figure_slots": [],
        },
        {
            "name": "Conclusion",
            "word_target": 200,
            "counts_toward_body": True,
            "prompt": "Answer the contract question in one paragraph; what would test it directly.",
            "subsections": [],
            "figure_slots": [],
        },
        {
            "name": "References",
            "word_target": 0,
            "counts_toward_body": False,
            "prompt": "APA 7 reference list, >= 30 sources, >= 70% peer-reviewed.",
            "subsections": [],
            "figure_slots": [],
        },
    ]
    total_body = sum(
        s["word_target"] for s in sections if s["counts_toward_body"]
    )
    return {
        "title": (
            "Does Barometric Pressure Affect Inflammatory Responses in "
            "Rheumatic Patients? A Systematic Review and Computational "
            "Pathway Analysis"
        ),
        "format": "APA 7",
        "sections": sections,
        "total_body_words": total_body,
    }


def scaffold_markdown(scaffold: Optional[dict] = None) -> str:
    """Render the scaffold as markdown (outline only, no drafted prose)."""
    scaffold = scaffold or paper_scaffold()
    lines = [f"# {scaffold['title']}", "", f"Format: {scaffold['format']}  ", f"Body word target: ~{scaffold['total_body_words']} words", ""]
    for section in scaffold["sections"]:
        target = section["word_target"]
        suffix = f" (~{target} words)" if target else ""
        lines.append(f"## {section['name']}{suffix}")
        lines.append(f"_{section['prompt']}_")
        for sub in section["subsections"]:
            lines.append(f"### {sub['name']}")
            lines.append(f"_{sub['prompt']}_")
        for slot in section["figure_slots"]:
            lines.append(f"- [ ] {slot}")
        lines.append("")
    return "\n".join(lines)
