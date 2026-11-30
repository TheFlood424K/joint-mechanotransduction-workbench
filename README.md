# Mechanotransduction Workbench

AI-powered workspace for **Mechanosensitive Ion Channels & Gene Expression in Rheumatic Conditions** — focusing on **PIEZO1, PIEZO2, TRPV4** and downstream inflammatory pathways (**NF-κB, IL-6, TNF-α**).

## Overview

This workspace provides a complete research environment for:
- **Literature Mining**: Automated retrieval from PubMed and Semantic Scholar
- **Causal Chain Extraction**: AI-powered parsing of mechanistic pathways (Stimulus → Channel → Signal → TF → Cytokine)
- **Knowledge Graph**: Structured storage with vector search for pathway tracing
- **Synthesis Tools**: Comparative tables, contradiction detection, literature review generation
- **Academic Integrity**: Verification layer to prevent plagiarism in generated content
- **Pathway Analysis**: Mathematical modeling of pressure → NF-κB → cytokine pathways
- **Mechanical vs HIF Decomposition**: Isolation calculator for barometric pressure-mediated inflammation
- **Symposium Presentation**: HTML slideshow generator for Honors Global Symposium
- **Core Text Compilation**: Publication-ready academic Markdown with integrity verification

## Architecture

```
mechanotransduction_workbench/
├── core/                    # Biomedical logic & schemas
│   ├── config.py           # Configuration management (Pydantic Settings)
│   ├── models.py           # Pydantic models (Stimulus, Transducer, CausalChain, PaperMetadata, etc.)
│   ├── database.py         # SQLAlchemy ORM + conversion functions
│   ├── vector_store.py     # sqlite-vec + sentence-transformers embeddings
│   ├── integrity.py        # Academic integrity verification (sliding-window SHA256)
│   └── __init__.py
├── ai/                     # Extraction & orchestration (17 modules)
│   ├── pubmed_client.py    # NCBI PubMed E-utilities async client
│   ├── semantic_scholar_client.py  # Semantic Scholar async client
│   ├── pdf_ingest.py       # PDF text extraction (pdfplumber + PyPDF2)
│   ├── extraction.py       # Local Qwen extraction (http://127.0.0.1:50191/v1)
│   ├── orchestration.py    # Pipeline orchestration (multi-stage, concurrency control)
│   ├── synthesis.py        # AI synthesis agent (tables, contradictions, reviews)
│   ├── structure.py        # Section 1 draft structural breakdown tools
│   ├── pathway_tracer.py   # Mathematical pathway tracing (pressure → NF-κB → IL1B/IL6/TNF/PTGS2)
│   ├── hif_isolation.py    # Mechanical vs HIF pathway decomposition calculator
│   ├── exports.py          # Visualization exports (JSON, Cytoscape.js, time-series, Sankey, model params)
│   ├── presentation.py     # HTML slideshow generator (reveal.js-style, speaker notes, citations, diagrams)
│   ├── compilation.py      # Core text compilation with integrity filter
│   └── __init__.py
├── interface/              # FastAPI backend + CLI
│   ├── main.py             # FastAPI app with lifespan, CORS, static files
│   ├── cli.py              # Typer CLI with 7 command groups
│   ├── routes/             # API routes
│   │   ├── papers.py       # Paper CRUD, search, import, vector search
│   │   ├── extraction.py   # Extraction trigger/status endpoints
│   │   ├── analysis.py     # Channel profiles, pathway traces, network graphs, differential expression
│   │   └── visualization.py # Charts (bar, heatmap, scatter, sankey, time-course, radar, boxplot, cytoscape)
│   └── static/             # Vanilla JS frontend (no build step)
│       ├── index.html      # Main HTML with 5-panel layout
│       ├── styles.css      # Calm muted palette, dark/light themes
│       ├── app.js          # Main app coordinator
│       ├── state.js        # Reactive state with localStorage persistence
│       ├── api.js          # API client module
│       ├── ui.js           # UI utilities (toasts, modals, markdown)
│       ├── storage.js      # localStorage persistence
│       ├── shortcuts.js    # Global keyboard shortcuts & command palette
│       ├── voice.js        # Voice input (Web Speech API)
│       └── panels/         # 5 interactive panels
data/                       # SQLite databases (auto-created)
tests/                      # Test suite (121 passing)
scripts/                    # Utility scripts
docs/                       # Documentation
```

## Quick Start

### Installation

```bash
# Using uv (recommended)
uv sync --all-extras

# Or with pip
pip install -e ".[dev,ai]"
```

### Configuration

```bash
cp .env.example .env
# Edit .env with your API keys:
# - NCBI_API_KEY (for PubMed)
# - SEMANTIC_SCHOLAR_API_KEY (for Semantic Scholar)
# - ANTHROPIC_API_KEY or OPENAI_API_KEY (optional, for cloud LLMs)
```

### Initialize Database

```bash
python -c "from mechanotransduction_workbench.core.database import init_db; init_db()"
# Or: mechano db init
```

### Collect Literature

```bash
# Run full pipeline with default queries (30+ curated studies)
mechano pipeline run --sync

# Or with custom queries
mechano pipeline run --sync --query "PIEZO1 joint pain" --query "TRPV4 osteoarthritis" --max 20
```

### Start API Server

```bash
uv run uvicorn mechanotransduction_workbench.interface.main:app --reload --host 127.0.0.1 --port 8000

# Or via CLI
mechano serve
```

### Access Web Dashboard

Open **http://127.0.0.1:8000** in browser — 5-panel accessible interface:
- **Panel 1** (Timeline & Progress) — Overview of papers, chains, statistics
- **Panel 2** (Pipeline Controller) — Run/monitor extraction pipelines with streaming logs
- **Panel 3** (Vector Search & Discovery) — Semantic search with voice input & filter chips
- **Panel 4** (Causal Chain Tracer) — Browse & trace pathways with autocomplete
- **Panel 5** (Synthesis Workbench) — Comparative tables, contradictions, literature reviews

## CLI Commands (Complete Reference)

### Literature Management
```bash
# Search PubMed and/or Semantic Scholar
mechano lit search "PIEZO1 osteoarthritis" --max 20 --source both

# Import papers from local PDFs
mechano lit import-pdfs ./pdfs --output papers.json
```

### Pipeline Execution
```bash
# Run full literature extraction pipeline (synchronous)
mechano pipeline run --sync --max 50

# Run with custom queries
mechano pipeline run --sync --query "PIEZO1 barometric pressure" --query "TRPV4 mechanical loading"

# Import PDFs during pipeline run
mechano pipeline run --sync --pdf-dir ./pdfs
```

### Database Operations
```bash
# Initialize database tables
mechano db init

# Show database statistics
mechano db stats
```

### Synthesis & Analysis
```bash
# Generate comparative table across papers
mechano synth compare --channel PIEZO1 --channel TRPV4 --cytokine IL-6 --cytokine TNF-a --output table.md

# Detect contradictions across papers
mechano synth contradictions --output contradictions.json

# Generate literature review
mechano synth review --topic "Mechanosensitive Channels in Rheumatic Conditions" --output review.md
```

### Vector Search
```bash
# Semantic search for papers
mechano search "barometric pressure joint pain" --type papers --top 10

# Semantic search for causal chains
mechano search "PIEZO1 NF-κB IL-6" --type chains --top 10
```

### Pathway Tracing
```bash
# Trace causal pathway from stimulus to cytokine
mechano trace barometric_pressure_drop PIEZO1 IL-6
mechano trace fluid_shear_stress TRPV4 TNF-a
```

### Phase 4: Presentation & Compilation
```bash
# Generate symposium presentation (HTML slideshow)
mechano presentation --output ./output/symposium.html --title "Pressure-Mediated Joint Pathology" --author "Research Team"

# Compile core text with academic integrity verification
mechano compile --output ./output/main_review.md --topic "Mechanotransduction in OA" --strict

# Generate complete final report package
mechano report --output ./output --topic "Mechanosensitive Channels in Joint Pathology"
# Produces: main_review.md, main_review.integrity.json, citation_report.json, compilation_summary.json
```

## Key Features

### 1. Biomedical Data Models (Complete Enum Coverage)
- **Stimuli**: Barometric pressure drop, fluid shear stress, mechanical loading, cyclic strain, static compression, substrate stiffness, cell stretch, osmotic stress
- **Transducers**: PIEZO1, PIEZO2, TRPV4, TRPV1, TRPA1, TRPC1, TRPC6, KCNA1, KCNQ, P2X, OTHER
- **Signals**: Ca²⁺ influx, Ca²⁺ release, ROS, MAPK, PI3K/AKT, Rho GTPase, OTHER
- **Transcription Factors**: NF-κB, AP-1, STAT3, HIF-1α, YAP/TAZ, MRTF-A, RUNX2, SOX9, NFAT, CREB, OTHER
- **Cytokines**: IL-6, IL-1β, TNF-α, IL-17, IL-23, IL-10, TGF-β, COX-2, PGE2, MMP-1, MMP-3, MMP-13, ADAMTS-4, ADAMTS-5, CCL2, CXCL8, OTHER
- **Cell Types**: Fibroblast-like synoviocyte, chondrocyte, osteoblast, osteoclast, mesenchymal stem cell, macrophage, T cell, B cell, neutrophil, endothelial cell, other
- **Disease Contexts**: Osteoarthritis, rheumatoid arthritis, psoriatic arthritis, ankylosing spondylitis, gout, systemic lupus erythematosus, healthy, other

### 2. Causal Chain Tracing
```python
from mechanotransduction_workbench.core.models import (
    CausalChain, Stimulus, Transducer, IntracellularSignal,
    TranscriptionFactorActivation, CytokineOutput,
    StimulusType, ChannelType, CellType, TranscriptionFactor, Cytokine, DiseaseContext
)

chain = CausalChain(
    stimulus=Stimulus(type=StimulusType.FLUID_SHEAR_STRESS, magnitude=10, unit="dyn/cm²"),
    transducers=[Transducer(channel=ChannelType.PIEZO1, pharmacological_modulation="Yoda1")],
    intracellular_signals=[IntracellularSignal(signal_type="Ca2+_influx")],
    transcription_factors=[TranscriptionFactorActivation(factor=TranscriptionFactor.NF_KB, fold_change=3.5)],
    cytokine_outputs=[CytokineOutput(cytokine=Cytokine.IL_6, measurement_type="mRNA", fold_change=4.2)],
    cell_type=CellType.FIBROBLAST_LIKE_SYNOVIOCYTE,
    disease_context=DiseaseContext.OSTEOARTHRITIS,
)

# Generate pathway trace
for step in chain.trace_pathway():
    print(step)
# Stimulus: fluid_shear_stress (10 dyn/cm²)
#   → Channel: PIEZO1 [Yoda1]
#   → Signal: Ca2+_influx
#   → TF: NF-κB (activated)
#   → Output: IL-6 (mRNA, 4.2x)
```

### 3. Mathematical Pathway Analysis (Phase 3)
```python
from mechanotransduction_workbench.ai.pathway_tracer import (
    MechanotransductionPathway, PressurePathwayTracer, trace_pressure_pathway
)

# Trace canonical pressure → cytokine pathways
result = trace_pressure_pathway(cytokine="IL-6", channel="PIEZO1")
print(f"Probability: {result.probability:.3f}")
print(f"Confidence: {result.confidence}")
print(f"Amplification: {result.amplification:.1f}x")
print(f"Pathway: {' → '.join(result.pathway_steps)}")

# Trace all target cytokines
tracer = PressurePathwayTracer()
all_traces = tracer.trace_all_pressure_pathways()
ranked = tracer.rank_pathways(
    [t for traces in all_traces.values() for t in traces],
    top_n=10
)
```

### 4. Mechanical vs HIF Isolation (Phase 3)
```python
from mechanotransduction_workbench.ai.hif_isolation import (
    HIFIsolationCalculator, isolate_from_chains, compute_pressure_pain_index
)

# Decompose cytokine regulation into mechanical vs HIF components
results = isolate_from_chains(chains)
for r in results:
    print(f"{r.cytokine}: Mechanical={r.mechanical_proportion*100:.1f}%, HIF={r.hif_proportion*100:.1f}%, Confidence={r.confidence}")

# Compute pressure pain index (mechanical transduction contribution)
pain_index = compute_pressure_pain_index(chains)
print(f"Pressure Pain Index: {pain_index:.4f}")
```

### 5. Visualization Exports (Phase 3)
```python
from mechanotransduction_workbench.ai.exports import (
    export_cytoscape_network, export_sankey_data, export_time_course_data,
    export_model_parameters, export_comprehensive
)

# Cytoscape.js network
network = export_cytoscape_network(chains)

# Sankey diagram
sankey = export_sankey_data(chains, min_flow=2)

# Time-series data
timeseries = export_time_course_data(chains)

# Model parameters for all channels
params = export_model_parameters()

# Comprehensive bundle
bundle = export_comprehensive(chains, pathways)
```

### 6. Literature Synthesis & Academic Integrity
```python
from mechanotransduction_workbench.ai.synthesis import (
    generate_comparison_table, detect_contradictions, generate_literature_review, export_review_markdown
)
from mechanotransduction_workbench.core.integrity import verify_generated_text, build_integrity_index

# Comparative table across papers
table_md = await generate_comparison_table(papers, focus_channels=[ChannelType.PIEZO1, ChannelType.TRPV4])

# Detect contradictions
contradictions = await detect_contradictions(papers)

# Generate full literature review
sections = await generate_literature_review(papers, topic="Mechanotransduction in OA")
markdown = await export_review_markdown(sections, "Review Title", ["Author"], "Abstract", papers)

# Academic integrity verification
filter = build_integrity_index(papers)
entry = verify_generated_text(
    text=markdown,
    prompt="Literature review on mechanotransduction",
    outline="\n".join(f"## {s.title}" for s in sections),
    source_ids=[p.pmid or p.doi for p in papers],
    filter_instance=filter,
)
assert entry.status == "passed"
```

### 7. Phase 4: Presentation & Core Text Compilation
```python
from mechanotransduction_workbench.ai.presentation import generate_symposium_presentation
from mechanotransduction_workbench.ai.compilation import compile_review_with_integrity, generate_final_report

# Generate HTML slideshow for symposium
result = await generate_symposium_presentation(
    papers=papers,
    output_path="./output/symposium.html",
    title="Mechanotransduction: Pressure-Mediated Joint Pathology",
    authors=["Research Team"],
)

# Compile publication-ready text with integrity filter
result = await compile_review_with_integrity(
    papers=papers,
    topic="Mechanosensitive Ion Channels in Rheumatic Conditions",
    output_path="./output/main_review.md",
    strict=True,
)

# Complete final report package
paths = await generate_final_report(
    papers=papers,
    output_dir="./output",
    topic="Mechanosensitive Ion Channels in Joint Pathology",
)
# Returns: markdown, integrity_report, citation_report, summary
```

## API Endpoints Summary

### Papers (`/api/papers`)
- `GET /search` - Search local database
- `GET /{paper_id}` - Get paper details with causal chains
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

## Development

### Run Tests
```bash
uv run pytest -v           # All 121 tests
uv run pytest tests/test_phase4.py -v  # Phase 4 specific tests
```

### Code Quality
```bash
uv run ruff check .
uv run ruff format .
uv run mypy mechanotransduction_workbench/
```

## Environment Variables

| Variable | Description | Required |
|----------|-------------|----------|
| `NCBI_API_KEY` | PubMed API key | Yes (for PubMed) |
| `NCBI_EMAIL` | Email for PubMed API | Yes (for PubMed) |
| `SEMANTIC_SCHOLAR_API_KEY` | Semantic Scholar API key | Yes (for Semantic Scholar) |
| `ANTHROPIC_API_KEY` | Anthropic API key | Optional |
| `OPENAI_API_KEY` | OpenAI API key | Optional |
| `OLLAMA_BASE_URL` | Local Ollama endpoint | Optional |
| `DATABASE_URL` | SQLite database path | No (default) |
| `VECTOR_DB_PATH` | Vector database path | No (default) |

## Test Suite Summary

**121 tests passing** across 7 test modules:
- `test_core_models.py` - Pydantic model validation
- `test_database.py` - SQLAlchemy ORM operations
- `test_integrity.py` - Academic integrity verification
- `test_vector_store.py` - Vector embeddings & search
- `test_synthesis.py` - Literature synthesis (comparison, contradictions, reviews)
- `test_phase2.py` - Phase 2 (expression profiles, Section 1 structure) + Phase 3 (pathway tracer, HIF isolation)
- `test_phase4.py` - Phase 4 (presentation generation, core text compilation, integrity verification, final report)

## License

MIT License - see LICENSE file for details.

## Citation

If you use this workbench in your research, please cite:
> Mechanotransduction Workbench: AI-powered analysis of mechanosensitive ion channels in rheumatic conditions.