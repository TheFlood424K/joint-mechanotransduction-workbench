# Mechanotransduction Workbench - State Cache

**Last Updated:** 2026-10-12  
**Current Phase:** **COMPLETE** - All Phases 1-4 Delivered

---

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

---

## Architecture Overview

```
mechanotransduction_workbench/
├── core/                    # Biomedical logic & schemas
│   ├── config.py           ✅ Configuration management (Pydantic Settings)
│   ├── models.py           ✅ Comprehensive Pydantic models (Stimulus, Transducer, CausalChain, PaperMetadata, etc.)
│   ├── database.py         ✅ SQLAlchemy ORM + conversion functions
│   ├── vector_store.py     ✅ sqlite-vec + sentence-transformers embeddings
│   ├── integrity.py        ✅ Academic integrity verification (sliding-window SHA256)
│   └── __init__.py         ✅ Exports
├── ai/                     # Extraction & orchestration
│   ├── pubmed_client.py    ✅ NCBI PubMed E-utilities async client
│   ├── semantic_scholar_client.py  ✅ Semantic Scholar async client
│   ├── pdf_ingest.py       ✅ PDF text extraction (pdfplumber + PyPDF2)
│   ├── extraction.py       ✅ AI-powered extraction using local Qwen (causal chains + channel expression profiles)
│   ├── orchestration.py    ✅ Pipeline orchestration (multi-stage with concurrency control)
│   ├── synthesis.py        ✅ Comparative tables, contradictions, literature reviews
│   ├── structure.py        ✅ Section 1 draft structural breakdown tools
│   ├── pathway_tracer.py   ✅ Mathematical pathway tracing (pressure → NF-κB → IL1B/IL6/TNF/PTGS2)
│   ├── hif_isolation.py    ✅ Mechanical vs HIF pathway decomposition calculator
│   ├── exports.py          ✅ Visualization exports (JSON, Cytoscape.js, time-series, Sankey, model params)
│   ├── presentation.py     ✅ HTML slideshow generator (reveal.js-style, speaker notes, citations, diagrams)
│   ├── compilation.py      ✅ Core text compilation with integrity filter
│   └── __init__.py         ✅ Exports (all 17 modules)
├── interface/              # FastAPI backend + HTML frontend
│   ├── main.py             ✅ FastAPI app with lifespan, CORS, static files
│   ├── cli.py              ✅ CLI with 4 command groups (lit, pipeline, db, synth, presentation, compile, report)
│   ├── routes/             ✅ API routes (papers, extraction, analysis, visualization)
│   │   ├── papers.py       ✅ Paper CRUD, search, import, vector search
│   │   ├── extraction.py   ✅ Extraction trigger/status endpoints
│   │   ├── analysis.py     ✅ Channel profiles, pathway traces, network graphs, differential expression
│   │   └── visualization.py ✅ Charts (bar, heatmap, scatter, sankey, time-course, radar, boxplot, cytoscape)
│   └── static/             ✅ Vanilla JS frontend (no build step)
│       ├── index.html      ✅ Main HTML with 4-panel layout
│       ├── styles.css      ✅ Calm muted palette, dark/light themes
│       ├── app.js          ✅ Main app coordinator
│       ├── state.js        ✅ Reactive state with localStorage persistence
│       ├── api.js          ✅ API client module
│       ├── ui.js           ✅ UI utilities (toasts, modals, markdown)
│       ├── storage.js      ✅ localStorage persistence
│       ├── shortcuts.js    ✅ Global keyboard shortcuts & command palette
│       ├── voice.js        ✅ Voice input (Web Speech API)
│       └── panels/
│           ├── pipeline.js   ✅ Pipeline Controller panel
│           ├── search.js     ✅ Vector Search & Discovery panel
│           ├── tracer.js     ✅ Causal Chain Tracer panel
│           ├── synthesis.js  ✅ Synthesis Workbench panel
│           └── overview.js   ✅ Timeline & Progress panel
data/                       # SQLite databases (auto-created)
tests/                      ✅ Test suite (121 passing)
scripts/                    ✅ Utility scripts
docs/                       ✅ Documentation
```

---

## Complete Implementation Map

### Phase 1: Foundation & Literature Mining (Weeks 1-2 | Oct 23, 2026) ✅ **COMPLETE**
- [x] Core config, models, database, vector store
- [x] Academic integrity verification layer (`core/integrity.py`)
- [x] Local Qwen extraction (`ai/extraction.py`) - endpoint: `http://127.0.0.1:50191/v1`, model: `qwen2.5-1.5b-instruct-qnn-npu`
- [x] Pipeline orchestration (`ai/orchestration.py`)
- [x] FastAPI app with lifespan, CORS, static files (`interface/main.py`)
- [x] Paper CRUD, search, import endpoints (`interface/routes/papers.py`)
- [x] Extraction trigger/status endpoints (`interface/routes/extraction.py`)
- [x] Literature collection CLI targeting 30+ curated studies
- [x] Web Dashboard - 4-panel accessible interface
  - Pipeline Controller with streaming logs & SSE
  - Vector Search & Discovery with voice input & filter chips
  - Causal Chain Tracer with dropdown autocomplete & evidence validation
  - Synthesis Workbench with comparative tables, contradictions, reviews

### Phase 2: Data Extraction & Target Profiling (Weeks 3-4 | Nov 6, 2026) ✅ **COMPLETE**
- [x] Automated extractors for PIEZO1, PIEZO2, TRPV4 expression profiles (`ai/extraction.py`)
- [x] Differential expression visualization routes - healthy vs inflamed (`interface/routes/analysis.py`, `visualization.py`)
- [x] Section 1 draft structural breakdown tools (`ai/structure.py`)
- [x] 18 new tests for Phase 2 features

### Phase 3: Computational Pathway Analysis (Weeks 5-6 | Nov 20, 2026) ✅ **COMPLETE**
- [x] Mathematical pathway tracer: pressure → NF-κB → IL1B/IL6/TNF/PTGS2 (`ai/pathway_tracer.py`)
- [x] HIF isolation calculator: decomposes mechanical vs HIF-driven cytokine regulation (`ai/hif_isolation.py`)
- [x] Structured exports: JSON, Cytoscape.js, time-series, Sankey, model parameters (`ai/exports.py`)
- [x] 23 new tests for Phase 3 features (41 total in test_phase2.py)

### Phase 4: Synthesis & Symposium Presentation (Weeks 7-8 | Nov 30, 2026) ✅ **COMPLETE**
- [x] Core text compilation with integrity.py filter (`ai/compilation.py`)
- [x] HTML slideshow preview generator for Honors Global Symposium (`ai/presentation.py`)
- [x] CLI commands: `mechano presentation`, `mechano compile`, `mechano report`

### Final Compliance Check (Dec 4, 2026) ✅ **COMPLETE**
- [x] Full regression test across all services (121 tests passing)
- [x] Updated CLAUDE.md with final project map
- [x] Documented run commands in README

---

## Environment Configuration

- **Local LLM Endpoint:** `http://127.0.0.1:50191/v1` (OpenAI-compatible)
- **Model ID:** `qwen2.5-1.5b-instruct-qnn-npu`
- **Database:** SQLite (`./data/mechanotransduction.db`)
- **Vector DB:** SQLite-vec (`./data/vectors.db`)
- **Embeddings:** `sentence-transformers/all-MiniLM-L6-v2` (384-dim)
- **API Keys:** Required for NCBI PubMed, Semantic Scholar (set in `.env`)

---

## Key Commands

```bash
# Install dependencies
uv sync --all-extras

# Initialize database
uv run python -c "from mechanotransduction_workbench.core.database import init_db; init_db()"

# Run FastAPI server
uv run uvicorn mechanotransduction_workbench.interface.main:app --reload --host 127.0.0.1 --port 8000

# CLI - Literature
uv run python -m mechanotransduction_workbench.interface.cli lit search "PIEZO1 osteoarthritis" --max 20
uv run python -m mechanotransduction_workbench.interface.cli lit import-pdfs ./pdfs --output papers.json

# CLI - Pipeline
uv run python -m mechanotransduction_workbench.interface.cli pipeline run --sync --max 50
uv run python -m mechanotransduction_workbench.interface.cli pipeline run --query "PIEZO1 joint pain" --query "TRPV4 cartilage"

# CLI - Database
uv run python -m mechanotransduction_workbench.interface.cli db init
uv run python -m mechanotransduction_workbench.interface.cli db stats

# CLI - Synthesis
uv run python -m mechanotransduction_workbench.interface.cli synth compare --channel PIEZO1 --cytokine IL-6 --output comparison.md
uv run python -m mechanotransduction_workbench.interface.cli synth contradictions --output contradictions.json
uv run python -m mechanotransduction_workbench.interface.cli synth review --topic "Mechanosensitive Channels in OA" --output review.md

# CLI - Phase 4: Presentation & Compilation
uv run python -m mechanotransduction_workbench.interface.cli presentation --output ./output/symposium.html --title "My Symposium"
uv run python -m mechanotransduction_workbench.interface.cli compile --output ./output/main_review.md --topic "My Topic"
uv run python -m mechanotransduction_workbench.interface.cli report --output ./output --topic "My Topic"

# CLI - Vector Search
uv run python -m mechanotransduction_workbench.interface.cli search "barometric pressure joint pain" --type papers --top 10

# CLI - Pathway Tracing
uv run python -m mechanotransduction_workbench.interface.cli trace barometric_pressure_drop PIEZO1 IL-6

# Run tests
uv run pytest -v

# Access web dashboard
# Open http://127.0.0.1:8000 in browser
```

---

## Web Dashboard - UI Layout & Accessibility Features

### Panel Structure (5 main panels matching honors roadmap)
| Shortcut | Panel | API Endpoints |
|----------|-------|---------------|
| `1` | Timeline & Progress (Overview) | `GET /api/papers`, `GET /api/chains`, `GET /api/papers/stats/summary` |
| `2` | Pipeline Controller | `POST /api/pipeline/run-sync`, `GET /api/papers/stats/summary` |
| `3` | Vector Search & Discovery | `GET /api/search/papers`, `GET /api/search/chains`, `POST /api/papers/search` |
| `4` | Causal Chain Tracer | `GET /api/chains`, `GET /api/search/chains`, `GET /api/chains/{id}` |
| `5` | Synthesis Workbench | `POST /api/synthesis/comparison-table`, `POST /api/synthesis/contradictions`, `POST /api/synthesis/literature-review`, `POST /api/synthesis/export-markdown` |

### Keyboard Shortcuts
| Key | Action |
|-----|--------|
| `1-5` | Switch panels (1=Overview, 2=Pipeline, 3=Search, 4=Tracer, 5=Synthesis) |
| `S` | Open Settings |
| `/` | Focus search input (in Search panel) |
| `R` | Run pipeline (in Pipeline panel) |
| `C` | Copy current output |
| `F` | Toggle Focus Mode |
| `Esc` | Close palette/modals |
| `Ctrl/Cmd + K` | Open Command Palette |

### Accessibility Features (AuDHD-friendly)
- **Less typing**: Voice input on search (Web Speech API), autocomplete chips for biomedical terms (PIEZO1, TRPV4, IL-6, NF-κB, etc.), saved/recent searches
- **Less clicking**: Large targets (≥48px), no drag/drop/hover-only, single-key shortcuts, command palette
- **Predictability**: Fixed layout, literal labels, always-visible status ("Idle", "Running: 42/120", "Error: reason"), no surprise modals
- **Focus (ADHD)**: Focus Mode toggle (single panel full-width), persistent progress strip for 4 milestones, clear next-step hints
- **Low sensory**: Calm muted palette, dark/light themes, `prefers-reduced-motion` respected, 16px minimum font with adjustable size, WCAG AA contrast
- **Memory/safety**: Autosave to localStorage (inputs, panel state, results), undo for clear/reset, copy buttons on all outputs
- **Full keyboard nav**: Visible focus rings, ARIA labels for screen readers

---

## API Endpoints Summary

### Papers (`/api/papers`)
- `GET /search` - Search local database
- `GET /{paper_id}` - Get paper with causal chains
- `POST /collect` - Trigger literature collection pipeline
- `POST /search/external` - Search PubMed/Semantic Scholar
- `GET /stats/summary` - Database statistics
- `GET /vector/search` - Semantic vector search

### Extraction (`/api/extraction`)
- `POST /run` - Run extraction on papers
- `GET /status/{job_id}` - Check extraction status

### Analysis (`/api/analysis`)
- `POST /channel-profile` - Channel expression profiles
- `GET /pathway-traces` - Complete pathway traces
- `GET /network` - Pathway network graph
- `POST /differential-expression` - Healthy vs inflamed comparison
- `GET /stimulus-response` - Stimulus-response relationships
- `GET /statistics/summary` - Overall statistics
- `GET /phase2-differential-expression` - PIEZO1/PIEZO2/TRPV4 healthy vs inflamed
- `GET /phase2-expression-summary` - Phase 2 channel summary

### Visualization (`/api/visualization`)
- `GET /channel-expression-bar` - Bar chart of channel expression
- `GET /cytokine-heatmap` - Cytokine fold change heatmap
- `GET /stimulus-response-scatter` - Stimulus magnitude vs response
- `GET /pathway-sankey` - Sankey diagram of pathway flows
- `GET /time-course` - Time course of cytokine expression
- `GET /differential-bar` - Expression comparison bar chart
- `GET /network-cytoscape` - Cytoscape.js network data
- `GET /summary-cards` - Dashboard summary statistics
- `GET /differential-expression-comprehensive` - Comprehensive diff expr
- `GET /differential-expression-boxplot` - Box plot visualization
- `GET /expression-profile-radar` - Radar chart profile

### Synthesis (`/api/synthesis`)
- `POST /comparison-table` - Comparative table across papers
- `POST /contradictions` - Detect contradictions
- `POST /literature-review` - Generate literature review
- `POST /export-markdown` - Export as academic Markdown

---

## Test Suite Summary

**121 tests passing** across:
- `test_core_models.py` - Pydantic model validation
- `test_database.py` - SQLAlchemy ORM operations
- `test_integrity.py` - Academic integrity verification
- `test_vector_store.py` - Vector embeddings & search
- `test_synthesis.py` - Literature synthesis (comparison, contradictions, reviews)
- `test_phase2.py` - Phase 2 (expression profiles, Section 1 structure) + Phase 3 (pathway tracer, HIF isolation)
- `test_phase4.py` - Phase 4 (presentation generation, core text compilation, integrity verification, final report)

---

## Next Steps (Post-Delivery)

The project is feature-complete for the Honors Global Symposium deliverable. Future enhancements could include:

1. **Real LLM integration** - Connect to local Qwen for production extraction
2. **Expanded paper corpus** - Scale to 100+ papers with full-text ingestion
3. **Advanced visualizations** - Interactive pathway explorer with Cytoscape.js in frontend
4. **Symposium rehearsal mode** - Timed presentation with speaker notes overlay
5. **Export formats** - PDF, PowerPoint export for presentation
---

## Honors modules (added 2026-11-30)

New package `mechanotransduction_workbench/honors/` producing the BIOL-240 honors contract artifacts (the pre-existing phases above remain untouched):

- `prisma.py` — PRISMA 2020 store (JSON, default `data/honors/prisma.json`): search records, screening decisions, `flow_counts()` / `flow_diagram_data()`, text + SVG flow rendering; `seed_data.json` holds the real 2026-11-30 PubMed searches (1,797 / 86 / 274 hits), the drafted Scopus string, the seeded bibliography (below), and the recorded literature gap assessment.
- `geo.py` — GEO series-matrix + platform-annotation download/parse (NCBI FTP, cached), probe mapping, and `cytokine_table()` (log2(x+1) transform; per-group means + log2FC). Verified against GSE55235/GPL96: IL1B/IL6/TNF group means match ground truth. `DATASETS` / `GROUP_RULES_BY_ACCESSION` wire nine RA synovium datasets (GSE55235, GSE55457, GSE77298, GSE1919, GSE12021-GPL96, and GSE48780 — RA-only by design, 83 RA samples with no comparison group, wired for RA-descriptive means with the limitation recorded in its registry entry; group rules verified against each series' own sample metadata 2026-12-02, IL1B/IL6/TNF tables computed for all six; plus a 2026-12-02 expansion pass adding GSE206848 — knee synovium, Healthy 7 / OA 7 / RA 2 with the small RA arm noted in its registry entry, GSE36700 — synovial biopsies, OA 5 / RA 7 with the series' SLE/microcrystalline/seronegative biopsies left unassigned, and GSE55584 — synovial membrane, OA 6 / RA 10; GSE56409 was checked and rejected — cultured stromal cells under low/high serum, no healthy group). GSE89408 (RNA-seq; its series matrix carries no expression table and GPL11154 has no annotation file) is wired separately through its supplementary count matrix: `COUNTS_DATASETS` / `cytokine_table_from_counts()` (gene-symbol rows, groups by column prefix — 28 healthy / 22 OA / 152 RA — GEO normalised values with the same log2(x+1) transform). The mechanotransduction panel (added 2026-12-02) extends the gene set to `PANEL_GENES` — IL1B/IL6/TNF plus PIEZO1, TRPV4, YAP1, WWTR1, PTGS2, NLRP3, CCL2, CXCL8 — via `panel_table()` / `panel_table_from_counts()` (gene-level rows only, same transform); `PANEL_PROBES` records the per-platform probe mapping verified against the GPL96/GPL570/GPL91 annotation files, with one gap: TRPV4 has no GPL91 probe, so GSE1919 panel tables carry ten genes. The counts path resolves CXCL8 through `COUNTS_GENE_ALIASES` (the GSE89408 matrix files it as IL8).
- `pathways.py` — STRING network/enrichment and Enrichr clients (httpx; network failures raise, never fabricate).
- `sources.py` — Bibliography source manager (JSON store) with contract stats (>=30 sources, >=70% peer-reviewed) and APA 7 reference formatting / bibliography export. `load_seed_sources()` seeds the verified library from `seed_data.json`: 170 sources — the research packet's 42 (41 annotated + the Section 4 joint-pressure paper), the Dec 2, 2026 literature addendum's 48 (47 new + Rock 2008 verified off the packet's flagged list), 11 from the Dec 2 widening pass (the addendum's 3 excluded PMIDs re-verified on PubMed, 7 further PubMed records the addendum search did not retrieve, and Qu 2021, verified via its publisher plus a citation index because it is not PubMed-indexed and is absent from MEDLINE Complete), 2 surfaced by Alex's authenticated WCU EBSCO/MEDLINE Complete session and cross-checked on PubMed (Kurauchi 2024; Wang 2026), and a 9-item non-peer-reviewed tier from the Dec 2 grey-literature mining pass (Research Square and bioRxiv preprints plus ORS 2024–2026 and ACR Convergence 2023 meeting abstracts, each verified at its DOI or stable programme page and seeded with `peer_reviewed=False` and the basis recorded; the tier's nearest touch on the gap is Dalix 2023 — RA FLS organoids under ≈13.3 kPa compressive pressure with an IL6 readout), 3 from a Dec 2 forward-citation chase over the project's key works (Kondo 2023; Savadipour 2023; Guo 2024 — three other chase finds, Nims 2024, Yan 2026, and Zhang 2026, were already in the library and were not duplicated), Shen 2026 (seeded Dec 2 after PubMed verification), 49 from the Dec 3, 2026 mining pass 2 for the project's other modules (physics 11, chemistry/pharmacology 11, treatments 10, epidemiology 7, methods 10 — all peer-reviewed, each carrying a `module` tag the original 116 lack; the pass's Haselwandter 2022 membrane-footprint companion, PMID 36166475, was verified by PubMed efetch), and 5 from the Dec 3, 2026 shear-stress deep dive (Smith 1995; Mohtai 1996; Wang 2010; Estell 2017; Piluso 2025 — all peer-reviewed and module-tagged). Every source carries a RAVEN assessment (`RavenAssessment`: Reputation, Ability to observe, Vested interest, Expertise, Neutrality — generated 2026-12-02 from PubMed publication types, grant agencies, and author affiliations; a source is flagged when any criterion clearly fails and stays in the library with the reason) plus its peer-reviewed basis and verification route; `stats()` reports the RAVEN pass/flag counts, every flagged source with its failing criteria, the non-peer-reviewed tier's count and share, and the per-module counts (`by_module`), and seeding refreshes those fields on already-stored entries. Live state 2026-12-03: 170 sources, 161 peer-reviewed (94.7%), RAVEN 122 pass / 48 flagged (the original 24 — 12 reviews on ability-to-observe, 2 commercial-company affiliations on vested interest — Interstem Co. and Kobayashi Pharmaceutical — Qu 2021 on reputation, and all 9 non-peer-reviewed tier items on reputation, with the Farrell ORS 2024 abstract additionally flagged on vested interest — plus 24 flagged among mining pass 2's 49, mostly developer-authored compound papers on vested interest/neutrality and small uncontrolled treatment pilots on reputation/ability-to-observe). A Dec 3, 2026 shear-stress deep dive then added 5 peer-reviewed, module-tagged sources (physics 4, chemistry 1), all RAVEN pass: Smith 1995 (PMID 8544017, the Palo Alto shear apparatus paper), Mohtai 1996 (PMID 8618168, IL-6 induction at 1.6 Pa fluid shear), Wang 2010 (PMID 20516073, shear → COX-2/PGE2/EP2-EP3 → NF-κB → IL-6), Estell 2017 (PMID 28716465, synoviocyte Ca²⁺ shear sensing), and Piluso 2025 (DOI 10.1016/j.jcjp.2025.100233, synovium-on-chip; DOI-only, its journal is not MEDLINE-indexed, verified via Crossref). The deep dive's two other key papers — Takahashi 1998 (PMID 9709180) and Kunitomo 2009 (PMID 19997826) — were already in the library and were not duplicated.
- `scaffold.py` — APA paper outline only (headings, word targets summing to ~1,750 body words, figure/table slots, prompts; no drafted prose).
- `checklist.py` — Pure `contract_checklist(state)` evaluation of the contract requirements; when the state carries the seed's `gap_assessment` (Dec 2, 2026 addendum verdict: gap stands, Terao 2014 swelling correction, 40 kPa in-vitro / ~260–350 hPa human floors), a tenth item records it.
- `timeline.py` — Project lifespan: `MILESTONES` (contract submission 2026-09-11 → deadline 2026-12-09), `DEADLINE = date(2026, 12, 9)`, `project_timeline(today)` with done/today/upcoming status, `days_to_deadline(today)`.
- `physics.py` — (added 2026-12-03) Pure record of the Dec 3, 2026 physics/chemistry/treatments deep-dive: `DOSE_LADDER` (Solis 2019 cyclic 2.0 kPa positive vs static null; Dalix 2023 ~13.3 kPa, the lowest synovial rung; ICE 2017 ~26 kPa n=1,260 IL-6 null; Shimomura 2014 40 kPa; the weather-scale rung recorded as [ABSENT]), `PHYSICS_CONSTANTS` (water bulk modulus 2.2 GPa → volume strain 9.1e-7 at 2 kPa [CALC]; Piezo1 T50 1.4 ± 0.1 mN/m, Lewis & Grandl 2015; weather-scale added membrane tension ~1e-4 mN/m upper bound; IAP ranges; poroelastic tau ~17 min–1 h; TRPV4 −37% osmolarity assay step; NF-κB p65 t½ 12–13 min), `PHARMACOLOGY` (Yoda1 EC50 17/27 µM mouse/human, Jedi1/2 ~200/158 µM, Dooku1 Yoda1-only blockade, GsMTx4, GSK1016790A, HC-067047, verteporfin with the Caire 2021 CTGF 19× and rat index 3.1→2.0 figures), `TREATMENTS` (A-GLOVES n=206 null, diff 0.10 [−0.47, 0.67]; viscosupplementation SMD −0.08, BMJ 2022; HBOT n=10 +101 kPa uncontrolled), `MODEL_PREDICTIONS` at 1–3 kPa static (linear 1.00–1.05 IL6 only; threshold 1.00; sensitized ≤1.01–1.1), `DETECTION_REQUIREMENT` (paired ddPCR, n≈25–60 pairs for a 1.10-fold IL6), and `PIEZO1_EXPRESSION_EXPLANATIONS` (the three ranked candidates for PIEZO1's flat-to-lower bulk expression — composition dilution leading — plus the tension-not-abundance caveat). The report's flagged 1988 synovial osmolality (404 mmol/kg) is deliberately excluded, and a test guards the exclusion.
- `atlas.py` — (added 2026-12-03) AMP single-cell atlas read-outs from Honors Packet 3 (Dec 2, 2026): `PHASE2_ATLAS` (Zhang 2023, ARK Portal; >314,000 cells, 79 donors; per-cluster mean log2CPM / % expressing for PIEZO1/TRPV4/YAP1/WWTR1 — PIEZO1 lining fibroblasts F-0 0.32/47.8, F-1 0.26/47.7, F-4 0.24/42.0; TRPV4 rare at 2.1% stromal / 2.4% myeloid; YAP1/WWTR1 stromal-restricted) and `PHASE1_ATLAS` (Zhang 2019, SCP279; 5,265 cells, RA only; fibroblast table — PIEZO1 SC-F4 3.37/51.8 — plus monocyte/B/T lineage maxima), with `ATLAS_FINDINGS` and `atlas_summary()`. The RA-vs-OA Phase 1 split remains behind ImmPort SDY998 registration.

CLI: `mechano honors` sub-app (`prisma-seed`, `prisma-flow`, `geo-cytokines` — with `--dataset` selecting the wired group rules, `geo-cytokines-counts` for RNA-seq count matrices, `geo-panel` / `geo-panel-counts` — the 11-gene mechanotransduction panel for one dataset, `geo-panel-all` — the panel for every wired dataset through the GEO cache, `pathway-string`, `pathway-enrichr`, `sources-seed`, `sources-stats` — now including the RAVEN pass/flag roll-up, flagged-source reasons, the non-peer-reviewed tier count/share, and per-module counts, `scaffold`, `checklist`, `timeline`, `physics` — dose ladder + constants + treatment probes + model predictions + the PIEZO1-expression explanations, `pharmacology` — compound table, `atlas` — AMP Phase 1 + Phase 2 read-outs). Tests: `tests/test_honors.py` (offline; httpx mocked — note `enrichr_add_list` must post multipart/form-data, pinned by `test_enrichr_add_list_posts_multipart` after the 2026-12-01 fix) and `tests/test_honors_timeline.py`.

---

## LLM providers

The LLM backend is selected with the `LLM_PROVIDER` environment variable, resolved by `Settings.active_llm()` in `core/config.py`:

- `local` (default, unchanged behavior) — the OpenAI-compatible endpoint at `LLM_BASE_URL` (local Qwen), no API key.
- `mcc` — the MyClaudeCode (MCC) local proxy at `MCC_BASE_URL` (default `http://127.0.0.1:8082/v1`). Set `MCC_API_KEY` to the proxy token from the MCC Admin UI (sent as `Authorization: Bearer <token>`), let it be detected from MCC's own .env file (below), and optionally `MCC_MODEL` (falls back to `LLM_MODEL` when unset).
- `ollama` — Ollama at `OLLAMA_BASE_URL` (the `/v1` OpenAI-compatible path is appended) with `OLLAMA_MODEL`.
- `auto` — MCC when a local instance is detected (below), otherwise the `local` endpoint.

**MCC auto-detection** (`detect_mcc()` / `Settings.detect_mcc_instance()` in `core/config.py`): when the provider is `mcc` or `auto` and no complete explicit MCC config exists (no `MCC_API_KEY` set and no manual entry made through `/model/config`), the workbench probes localhost candidates — the configured `MCC_BASE_URL` first, then the default `http://127.0.0.1:8082/v1` — with `GET {base}/models` (≤1.5s per candidate, configured key sent when present; results cached for 10s). Outcomes: `READY` (instance responded; auto-connect with its base URL and, when `MCC_MODEL` is unset, its first reported model), `NEEDS_KEY` (instance answered 401/403; the detected base URL is still used so a key entered later reaches the right place), `NOT_FOUND` (nothing usable responded; the configured endpoint is used as before). Explicit env config and manual entries always take precedence — detection never overrides them, and a non-localhost `MCC_BASE_URL` disables detection entirely. Explicitly selected `local`/`ollama` providers are never probed.

**MCC API key from MCC's own .env:** when no key is configured directly, `Settings.effective_mcc_api_key()` falls back to reading the key out of MCC's own .env file (`load_mcc_env_key()` / `mcc_env_file_candidates()` in `core/config.py`). Candidates, in order: the `MCC_ENV_FILE` setting when set; otherwise MCC's likely config locations under each user profile — on Windows the `C:\Users\ADMIN_malex` profile first (the account MCC runs under on Alex's machine), then the current user's profile — `.mcc/.env`, `.myclaudecode/.env`, `.config/mcc/.env`, `.config/myclaudecode/.env`, plus `AppData/Local` and `AppData/Roaming` `MCC` / `MyClaudeCode` folders on Windows. Variable names tried, in order: `ANTHROPIC_AUTH_TOKEN` (the client token, per MCC's own documentation in FiredMosquito831/my-claude-code), then `MCC_API_KEY`, `MCC_TOKEN`, `MCC_PROXY_TOKEN`, `API_KEY`, `PROXY_TOKEN`, `AUTH_TOKEN`, `MCC_KEY`, `MCC_ACCESS_TOKEN`, `ACCESS_TOKEN`, `OPENAI_API_KEY`. `ANTHROPIC_API_KEY` is deliberately never read as a client token: in MCC's .env it is MCC's upstream Anthropic provider key — a different credential that a client must not present to the proxy. When the `MCC_CONFIG_DIR` environment variable is set, `$MCC_CONFIG_DIR/.env` heads the candidate list. Files are decoded as UTF-16 when they carry a BOM or NUL padding (Windows editors often save .env files that way), otherwise UTF-8. `PORT` / `HOST` / `MODEL` are read from the same file (`probe_mcc_env_values`): an instance on a non-default port is followed automatically (`Settings.effective_mcc_base_url()`, used by detection and provider resolution whenever `MCC_BASE_URL` is still the default), and MCC's `MODEL` is the model fallback ahead of `LLM_MODEL`. A key found there is used exactly like a configured one — Bearer token in detection probes, provider resolution, `api_key_set` in `/model/config` — and is never echoed in responses or copied into this project. Precedence: manual runtime entries and the process environment outrank MCC's .env; it only fills the gap. A missing, unreadable, or keyless file changes nothing (NEEDS_KEY / manual entry as before).

**When MCC's .env is found but not readable:** on Alex's machine the file sits under `C:\Users\ADMIN_malex\...` while the workbench normally runs as `malex`, so Windows ACLs can make a candidate file exist yet deny the read. `probe_mcc_env_key()` (and `Settings.mcc_env_file_blocked`) distinguish that PermissionError case from a missing file instead of silently skipping it; `/model/config` then reports `mcc_env_blocked: true` and the Settings panel shows a hint next to the MCC status. The fix is `scripts/start-workbench-admin.ps1`: an opt-in launcher that checks elevation (`is_windows_admin()` in `core/config.py` wraps `IsUserAnAdmin`), relaunches itself through the standard UAC prompt (`Start-Process -Verb RunAs`) when unelevated, and once elevated starts the backend with the canonical `uv run uvicorn mechanotransduction_workbench.interface.main:app` command (extra args pass through) — the elevated process reads the .env through the ordinary candidate search. Setting `MCC_ENV_FILE` to a readable copy is the non-elevated alternative. There is no silent elevation path, and the normal start is unchanged.

**Manual-entry fallback:** for the `mcc`/`auto` providers, `/model/config` responses include `mcc_status` (`connected` / `needs_key` / `not_found`, or null when detection does not apply), `needs_manual_entry` (true when no usable instance was auto-detected), and `api_key_set` (the key itself is never returned). When `needs_manual_entry` is set, the base URL and API key can be submitted through the existing `POST /model/config` update (new `api_key` field; stored as the MCC settings for both `mcc` and `auto`) and take effect immediately as explicit configuration. The dashboard Settings panel is wired to this endpoint (`api.getModelConfig()` / `api.updateModelConfig()` in `static/api.js`; `loadModelConfig()` / `renderModelConfig()` in `static/ui.js`): on open it GETs `/model/config` and shows the active provider, base URL, and model, plus a literal MCC status line (`MCC: connected` / `MCC: found — needs an API key` / `MCC: not found — enter details manually`; hidden when `mcc_status` is null) and a manual-entry note when `needs_manual_entry` is set. Saving POSTs `{base_url, model, api_key?}` — the key field is never pre-filled (an omitted key keeps the saved one; `api_key_set` only drives a "key saved" hint) — then re-GETs and displays the confirmed state; changing the provider select POSTs `{provider}` and re-reads that provider's values. `/model/config` is the source of truth for the AI provider: the panel's AI fields no longer come from localStorage or the file-backed `/api/settings` store. The workbench server URL remains a separate browser-side localStorage setting (it decides where `api.js` sends requests) under its own "Dashboard Connection" heading, with the backend `/health` test button. Wiring tests: `tests/test_settings_ui_wiring.py`.

`LocalQwenClient` (`ai/extraction.py`) takes its default base URL, model, and API key from `active_llm()`; the `/model/config` API reports and updates the active provider's settings at runtime. Tests: `tests/test_llm_provider.py` (offline; httpx mocked, detection covered via MockTransport plus patched-detection resolution tests).

---

## Packaged executable (mechano.exe)

`mechano_launcher.py` is the PyInstaller entry point (built by `.github/workflows/build-exe.yml`, which also bundles `honors/seed_data.json` via `--add-data`). With arguments it hands control to the same Typer app as the `mechano` console script, unchanged. With **no** arguments (the double-click case, added 2026-12-02) it instead starts the web UI — the FastAPI app from `interface/main.py` served by uvicorn on `settings.host`/`settings.port` (127.0.0.1:8000) — polls `/health`, opens the default browser once the server answers, and serves in the foreground. Routing/readiness logic: `should_launch_ui()` / `wait_for_health()` / `open_browser_when_ready()` in the launcher; tests in `tests/test_launcher.py` (server and browser mocked; no port bound).

**Known gap:** PyInstaller does not bundle the dashboard's static frontend (`interface/static/`), so the frozen exe's `/` falls back to the API placeholder page and `/static/*` 404s (verified with a local build 2026-12-02; the API itself, `/health`, and `/api/model/config` all answer 200). Fix: add `--add-data "mechanotransduction_workbench/interface/static;mechanotransduction_workbench/interface/static"` to the PyInstaller step in `build-exe.yml` — a workflow-file change, so it has to be committed outside the Muse GitHub App (same constraint as the workflow file itself).
