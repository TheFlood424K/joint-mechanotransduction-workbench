# Mechanotransduction Workbench — User Guide

Welcome to the Mechanotransduction Workbench desktop application. This guide covers the WinUI3 desktop client that connects to the FastAPI backend for mechanotransduction research data management, literature extraction, pathway tracing, and synthesis.

## System Requirements

- Windows 10 (version 1809 or later) or Windows 11
- .NET 10 runtime (or self-contained build)
- FastAPI backend running at `http://127.0.0.1:8000`

## Launching the App

### From Source

```powershell
cd Mechanotransduction.Workbench.WinUI3
dotnet run
```

### Desktop Shortcut

A desktop shortcut has been created targeting `dotnet run` in the WinUI3 project directory. Double-click it to launch.

## Application Layout

The main window uses a navigation shell with:

| Area | Description |
|------|-------------|
| **Title Bar** | App title, window controls, app icon |
| **Left Pane** | Navigation menu with 6 sections: Overview, Pipeline, Search, Tracer, Synthesis, Settings |
| **Pane Footer** | Link to FastAPI backend docs, app version |
| **Content Area** | The currently selected view's content, scrollable |
| **Command Bar** | Top bar with Refresh and Settings buttons |

## Panels

### 1. Overview (Timeline & Progress)

View high-level statistics about your mechanotransduction research data.

**Stats Cards:**
- **Total Papers** — Number of research papers in the database
- **Causal Chains** — Number of extracted causal chains
- **PIEZO1 Studies** — Papers mentioning PIEZO1
- **TRPV4 Studies** — Papers mentioning TRPV4

**Actions:**
- **Refresh** — Reload data from the backend
- **Recent Activity** — Displays recent system activity
- Error messages appear below if data loading fails

### 2. Pipeline (Phase I: Literature Tools)

Control literature collection and extraction jobs that connect to the FastAPI backend.

**Actions:**
- **Run Pipeline (Sync)** — Execute the full pipeline synchronously against the backend
- **Collect from PubMed** — Trigger literature collection from PubMed

**Status Display:**
- Pipeline status text shows current operation state
- Error messages appear if operations fail

### 3. Search (Phase II: Expression Matrix)

Perform semantic vector search across mechanotransduction literature.

**How to use:**
1. Enter a search query in the **Search Query** text box (e.g., "PIEZO1 osteoarthritis joint pain")
2. Click **Search** or press Enter
3. Results display below the search box

### 4. Tracer (Phase III: Kinetic Simulator)

Trace causal pathways through mechanotransduction signaling.

**How to use:**
1. Enter a **Stimulus** (e.g., `barometric_pressure_drop`)
2. Enter a **Transducer** (e.g., `PIEZO1`)
3. Enter a **Cytokine** (e.g., `IL-6`)
4. Click **Trace Pathway**

**Results:** The pathway trace result appears below the form.

### 5. Synthesis (Phase IV: Manuscript Hub)

Generate comparative analyses, detect contradictions, and produce literature reviews.

**Channel Selection:** Choose from PIEZO1, PIEZO2, or TRPV4.

**Cytokine Selection:** Choose from IL-6, IL-1B, TNF, or PTGS2.

**Actions:**
- **Generate Comparison Table** — Create a comparative table across papers for the selected channel and cytokine
- **Detect Contradictions** — Identify contradictory findings in the literature
- **Export Markdown** — Export synthesis results as Markdown
- **Generate Review** — Generate a full literature review document

**Results:** Output appears below the action grid.

### 6. Settings

**API Configuration:**
- **Backend URL** — The FastAPI backend endpoint (read-only, defaults to `http://127.0.0.1:8000`)

**About:**
- App name and version
- Technology stack description

## Keyboard Shortcuts

| Key | Action |
|-----|--------|
| `1` | Switch to Overview panel |
| `2` | Switch to Pipeline panel |
| `3` | Switch to Search panel |
| `4` | Switch to Tracer panel |
| `5` | Switch to Synthesis panel |
| `S` | Open Settings |
| `/` | Focus search input (in Search panel) |
| `R` | Run pipeline (in Pipeline panel) |
| `C` | Copy current output |
| `F` | Toggle Focus Mode |
| `Esc` | Close palettes/modals |
| `Ctrl`+`K` | Open Command Palette |

## Accessibility Features

- **High-contrast theme-aware colors** — Biology-inspired palette works in light and dark modes
- **Large touch targets** — All buttons ≥48px for easy interaction
- **Full keyboard navigation** — Visible focus rings, ARIA labels for screen readers
- **Reduced motion** — Respects `prefers-reduced-motion` system setting
- **Adjustable text** — 16px minimum font size with WCAG AA contrast

## Troubleshooting

| Issue | Solution |
|-------|----------|
| App won't launch | Ensure .NET 10 runtime is installed; run `dotnet --info` to verify |
| "Connection refused" errors | Start the FastAPI backend: `uv run uvicorn mechanotransduction_workbench.interface.main:app --reload --host 127.0.0.1 --port 8000` |
| Search returns no results | Verify backend is running and papers are imported; check the Pipeline panel |
| Button appears disabled | The backend may be unreachable; check network connectivity to `http://127.0.0.1:8000` |

## Backend API

The desktop client communicates with the FastAPI backend at `http://127.0.0.1:8000`. Full API documentation is available at `http://127.0.0.1:8000/docs` (accessible via the Pane Footer link).

## Version

Mechanotransduction Workbench v0.1.0 — FastAPI backend + WinUI3 desktop client