# AGENTS.md — Mechanotransduction Workbench

Full project state lives in `CLAUDE.md`. The operator instructions below
mirror the ones there; if they ever differ, `CLAUDE.md` wins.

## Operator Instructions for AI Agents — READ FIRST

This repo belongs to Alex, a WCU student. He is AuDHD: do the technical work
yourself instead of handing him commands to run, and report back in short,
chunked, plain-language messages — one clear next action at a time, concrete
numbers, no walls of text, no menus for small decisions.

### Trigger

When Alex says **"start the program"**, "run the workbench", "run the honors
workflow", or asks for any honors output (PRISMA numbers, the cytokine table,
pathway results, deadline/checklist status), run the honors workflow below
yourself, end to end, and report the results. Do not reply with instructions
for him to run it.

### The honors run (in order)

All commands from the repo root. (`mechano` is the installed console script
and is equivalent.)

1. **Where the project stands**
   `uv run python -m mechanotransduction_workbench.interface.cli honors timeline`
   Deadline: **Wednesday, December 9, 2026** (extended from Dec 4 by
   Professor Eckardt). Report the days remaining and the next milestone.
2. **PRISMA**
   `... honors prisma-seed` then `... honors prisma-flow`
   Records identified must total **2,157** (1,797 + 86 + 274 from the seeded
   PubMed searches). If the total differs, stop and diagnose — do not report
   the wrong number.
3. **GEO cytokine table**
   `... honors geo-cytokines <series_matrix_file> <annot_file> -o cytokine_table.csv`
   Dataset GSE55235 with the GPL96 annotation. The data files are not in the
   repo; if they are not under `./data/`, ask Alex where they are. Verify the
   output against the known-good group means (log2(x+1)): IL1B H 7.51 /
   OA 6.45 / RA 6.95; IL6 H 8.74 / OA 5.94 / RA 7.01; TNF H 5.62 / OA 4.51 /
   RA 4.11.
4. **Pathways (live network — real results or a real error, never invented)**
   `... honors pathway-string IL1B IL6 TNF`
   `... honors pathway-enrichr IL1B IL6 TNF`
   A healthy Enrichr run returns KEGG_2021_Human terms (expect Rheumatoid
   arthritis and IL-17 signaling near the top for these genes).
5. **Contract progress**
   `... honors sources-stats` and `... honors checklist`
   Contract requires >= 30 sources, >= 70% peer-reviewed, 8-10 page APA paper.
6. **Paper outline (only when he asks)**
   `... honors scaffold` — an outline with word targets. See the integrity
   boundary below.

### Verification rules — green tests are NOT proof

- This project has already shipped a feature whose unit tests were green
  while the real command failed (Enrichr posted the wrong content type; its
  tests mocked httpx and never saw the real API). Do not repeat that.
- After any change, run the **real command** end to end and check its output
  against the known-good values above before claiming it works.
- Never report success you did not observe. If a command fails, say so,
  diagnose it, fix it, and re-run it. Network failures must surface as
  failures — never fabricate numbers, terms, or sources.
- Before claiming done: `uv run pytest` — full suite green (153 tests as of
  2026-12-01). Note that a few legacy tests are hollow (type-only or
  `len(...) >= 0` assertions); passing them proves nothing — prefer real runs.

### Academic integrity boundary

Tooling, data runs, source verification, and pulling key numbers are your
job. The honors paper's analysis choices, argument, and words are Alex's.
**Never draft paper prose.** The scaffold stays an outline.
