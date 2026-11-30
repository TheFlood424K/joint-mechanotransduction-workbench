# Mechanotransduction Workbench — API Reference

This document describes the FastAPI backend API endpoints consumed by the WinUI3 desktop client. Base URL: `http://127.0.0.1:8000`

Interactive documentation is available at `http://127.0.0.1:8000/docs` (Swagger UI) and `http://127.0.0.1:8000/redoc` (ReDoc).

## Papers (`/api/papers`)

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/papers/search` | Search papers in the local database |
| `GET` | `/api/papers/{paper_id}` | Get a specific paper with its causal chains |
| `POST` | `/api/papers/collect` | Trigger literature collection pipeline |
| `POST` | `/api/papers/search/external` | Search PubMed / Semantic Scholar externally |
| `GET` | `/api/papers/stats/summary` | Database statistics summary |
| `GET` | `/api/papers/vector/search` | Semantic vector search across papers |

## Extraction (`/api/extraction`)

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/extraction/run` | Run extraction on papers |
| `GET` | `/api/extraction/status/{job_id}` | Check extraction job status |

## Analysis (`/api/analysis`)

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/analysis/channel-profile` | Get channel expression profiles |
| `GET` | `/api/analysis/pathway-traces` | List complete pathway traces |
| `GET` | `/api/analysis/network` | Pathway network graph data |
| `POST` | `/api/analysis/differential-expression` | Healthy vs inflamed comparison |
| `GET` | `/api/analysis/stimulus-response` | Stimulus-response relationships |
| `GET` | `/api/analysis/statistics/summary` | Overall analysis statistics |
| `GET` | `/api/analysis/phase2-differential-expression` | PIEZO1/PIEZO2/TRPV4 differential expression |
| `GET` | `/api/analysis/phase2-expression-summary` | Phase 2 channel expression summary |

## Visualization (`/api/visualization`)

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/visualization/channel-expression-bar` | Channel expression bar chart |
| `GET` | `/api/visualization/cytokine-heatmap` | Cytokine fold-change heatmap |
| `GET` | `/api/visualization/stimulus-response-scatter` | Stimulus magnitude vs response scatter |
| `GET` | `/api/visualization/pathway-sankey` | Pathway flow Sankey diagram |
| `GET` | `/api/visualization/time-course` | Cytokine time-course data |
| `GET` | `/api/visualization/differential-bar` | Expression comparison bar chart |
| `GET` | `/api/visualization/network-cytoscape` | Cytoscape.js network data |
| `GET` | `/api/visualization/summary-cards` | Dashboard summary statistics |
| `GET` | `/api/visualization/differential-expression-comprehensive` | Comprehensive differential expression |
| `GET` | `/api/visualization/differential-expression-boxplot` | Box plot visualization |
| `GET` | `/api/visualization/expression-profile-radar` | Radar chart expression profile |

## Synthesis (`/api/synthesis`)

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/synthesis/comparison-table` | Comparative table across papers |
| `POST` | `/api/synthesis/contradictions` | Detect contradictions in literature |
| `POST` | `/api/synthesis/literature-review` | Generate literature review |
| `POST` | `/api/synthesis/export-markdown` | Export synthesis as Markdown |

## CLI Commands

The desktop app includes a CLI for backend operations:

```powershell
# Literature
uv run python -m mechanotransduction_workbench.interface.cli lit search "PIEZO1 osteoarthritis" --max 20
uv run python -m mechanotransduction_workbench.interface.cli lit import-pdfs ./pdfs --output papers.json

# Pipeline
uv run python -m mechanotransduction_workbench.interface.cli pipeline run --sync --max 50
uv run python -m mechanotransduction_workbench.interface.cli pipeline run --query "PIEZO1 joint pain" --query "TRPV4 cartilage"

# Database
uv run python -m mechanotransduction_workbench.interface.cli db init
uv run python -m mechanotransduction_workbench.interface.cli db stats

# Synthesis
uv run python -m mechanotransduction_workbench.interface.cli synth compare --channel PIEZO1 --cytokine IL-6 --output comparison.md
uv run python -m mechanotransduction_workbench.interface.cli synth contradictions --output contradictions.json
uv run python -m mechanotransduction_workbench.interface.cli synth review --topic "Mechanosensitive Channels in OA" --output review.md

# Presentation & Compilation (Phase 4)
uv run python -m mechanotransduction_workbench.interface.cli presentation --output ./output/symposium.html --title "My Symposium"
uv run python -m mechanotransduction_workbench.interface.cli compile --output ./output/main_review.md --topic "My Topic"
uv run python -m mechanotransduction_workbench.interface.cli report --output ./output --topic "My Topic"

# Vector Search
uv run python -m mechanotransduction_workbench.interface.cli search "barometric pressure joint pain" --type papers --top 10

# Pathway Tracing
uv run python -m mechanotransduction_workbench.interface.cli trace barometric_pressure_drop PIEZO1 IL-6
```

## Data Models

### Paper
- `id` — Unique paper identifier
- `title` — Paper title
- `abstract` — Paper abstract
- `authors` — List of authors
- `journal` — Publication journal
- `year` — Publication year
- `doi` — DOI identifier
- `pmid` — PubMed ID
- `causal_chains` — Associated causal chains

### Causal Chain
- `id` — Unique chain identifier
- `stimulus` — Mechanical stimulus (e.g., pressure drop)
- `transducer` — Mechanosensitive channel (e.g., PIEZO1)
- `cytokine` — Inflammatory cytokine (e.g., IL-6)
- `evidence` — Evidence strength and source
- `paper_id` — Source paper reference

### Channel Expression Profile
- `channel` — Channel name (PIEZO1, PIEZO2, TRPV4)
- `tissue` — Tissue type
- `condition` — Healthy or inflamed
- `expression_level` — Relative expression value
- `fold_change` — Fold change vs healthy baseline

## Error Handling

All endpoints return standard HTTP status codes:
- `200` — Success
- `400` — Bad request (validation error)
- `404` — Resource not found
- `500` — Internal server error

Error responses include a JSON body with an `error` or `detail` field describing the issue.

## Version

API v0.1.0 — Mechanotransduction Workbench backend