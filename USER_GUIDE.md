# Mechanotransduction Workbench - User Guide

Mechanotransduction Workbench is a desktop application for your Honors BIOL 240 systematic review on barometric pressure → mechanotransduction → NF-κB → cytokines. It consists of a **FastAPI backend** (running on http://127.0.0.1:8000) and a **WinUI3 desktop client**.

---

## Prerequisites

Before using the program, ensure:

- **Backend server is running** — Start it with:
  ```
  uv run uvicorn mechanotransduction_workbench.interface.main:app --reload --host 127.0.0.1 --port 8000
  ```
  The backend must be running before the desktop app can connect to it.
- **Desktop shortcut** — `Mechanotransduction Workbench.lnk` on your desktop (double-click to launch).
- **Local LLM endpoint** — The AI model endpoint (`http://127.0.0.1:50191/v1`) must be running for causal chain extraction features.

---

## Launching the Application

1. Double-click the **Mechanotransduction Workbench** shortcut on your desktop.
   - Or run from terminal: `uv run python -m mechanotransduction_workbench.interface.cli`
2. The app window opens with the title **"Mechanotransduction Workbench"**.
3. The left navigation panel shows: Overview, Pipeline, Search, Tracer, Synthesis, Settings.
4. The app connects to the FastAPI backend at `http://127.0.0.1:8000`.

If you see "Server not connected," verify the backend is running on port 8000.

---

## Navigation

Use the left sidebar to switch panels:

| Key | Panel | Purpose |
|-----|-------|---------|
| `1` | **Overview** | Timeline, paper count, causal chain stats |
| `2` | **Pipeline** | Run literature extraction pipeline |
| `3` | **Search** | Vector search papers and causal chains |
| `4` | **Tracer** | Trace causal chains (pressure → NF-κB → cytokines) |
| `5` | **Synthesis** | Comparative tables, contradictions, literature reviews |
| `S` | **Settings** | Configure AI model and backend connection |

You can also click the panel names in the left navigation.

---

## Settings — Configuring AI Model

**Important:** The Settings panel is where you configure the AI model used for causal chain extraction. To change model settings:

1. Click **Settings** in the left navigation (or press `S`).
2. Under **AI Model Configuration**, you will see:
   - **Base URL** — The LLM endpoint URL (default: `http://127.0.0.1:50191/v1`)
   - **Model** — The model ID (default: `qwen2.5-1.5b-instruct-qnn-npu`)
   - **Temperature** — Controls randomness (default: 0.1, editable: click and type a new value like 0.5)
   - **Max Tokens** — Maximum tokens per response (default: 4096)
   - **Timeout (seconds)** — Request timeout (default: 120)

3. Scroll down in the Settings panel to see **Max Tokens**, **Timeout**, and the action buttons:
   - **Load from Backend** — Fetches model config from the FastAPI backend
   - **Test Connection** — Verifies the AI endpoint is reachable
   - **Save to Backend** — Saves your model configuration to the backend

4. To change **Temperature**: Click the Temperature field, type a new value (e.g., `0.5`), and press Enter.
5. To change **Max Tokens**: Click the Max Tokens field, type a new value, and press Enter.
6. To change **Timeout**: Click the Timeout field, type a new value (in seconds), and press Enter.
7. Click **Test Connection** to verify your AI endpoint is working.
8. Click **Save to Backend** to persist your settings.

**Status messages** appear below the buttons, showing success (green) or error (red) status.

---

## Overview Panel

Shows your review progress:
- Total papers collected
- Total causal chains extracted
- Connection status to the FastAPI backend
- Quick stats for your barometric pressure → NF-κB → cytokines review

---

## Pipeline Panel

Run the literature extraction pipeline:
- **Run pipeline** — Starts extracting causal chains from collected papers
- **Sync mode** — Processes papers sequentially (recommended for small batches)
- **Query filtering** — Limit pipeline to specific search terms (e.g., "PIEZO1 joint pain")

---

## Search Panel

Search papers and causal chains using vector (semantic) search:
- Enter a search query (e.g., "barometric pressure joint pain")
- Filter by type: Papers or Causal Chains
- Voice input available — click the microphone icon to speak your query
- Results show relevance scores and paper metadata

---

## Tracer Panel

Trace mechanistic pathways:
- Select a stimulus (e.g., barometric pressure drop)
- Select a mechanosensitive channel (e.g., PIEZO1)
- Select a cytokine (e.g., IL-6)
- View the causal chain with evidence validation
- Dropdown autocomplete for biomedical terms

---

## Synthesis Panel

Generate academic synthesis outputs:
- **Comparison table** — Compare channels, cytokines, or papers side by side
- **Contradictions** — Detect conflicting findings across studies
- **Literature review** — Generate a full literature review section
- **Export markdown** — Save synthesis output as academic Markdown

---

## Step-by-Step: Complete Your Honors Systematic Review

Here's how to use this program for your barometric pressure → mechanotransduction → NF-κB → cytokines review:

### Step 1: Start the Backend
```bash
uv run uvicorn mechanotransduction_workbench.interface.main:app --reload --host 127.0.0.1 --port 8000
```
Verify it's running: open http://127.0.0.1:8000/docs in your browser.

### Step 2: Launch the Desktop App
Double-click the **Mechanotransduction Workbench** shortcut on your desktop.

### Step 3: Configure AI Model (Settings Panel)
1. Go to Settings (press `S` or click Settings in the sidebar).
2. Verify Base URL points to your LLM endpoint (default: `http://127.0.0.1:50191/v1`).
3. Verify Model is set to your desired model (default: `qwen2.5-1.5b-instruct-qnn-npu`).
4. Adjust Temperature (lower = more deterministic, e.g., 0.1; higher = more creative, e.g., 0.7).
5. Click **Test Connection** to confirm the endpoint responds.
6. Click **Save to Backend** to persist settings.

### Step 4: Collect Literature (Pipeline Panel)
1. Go to Pipeline (press `2` or click Pipeline).
2. Click **Run pipeline** to extract causal chains from your paper corpus.
3. Monitor progress in the streaming log.
4. For targeted extraction, add search queries like "PIEZO1 barometric pressure" or "TRPV4 NF-κB cytokines".

### Step 5: Search and Discover (Search Panel)
1. Go to Search (press `3` or click Search).
2. Enter queries like "barometric pressure mechanotransduction" or "NF-κB IL-6 cytokines".
3. Use voice input by clicking the microphone icon.
4. Review results and save relevant papers.

### Step 6: Trace Causal Pathways (Tracer Panel)
1. Go to Tracer (press `4` or click Tracer).
2. Select: Stimulus = Barometric pressure drop, Channel = PIEZO1, Cytokine = IL-6.
3. View the causal chain with evidence from your papers.
4. Validate evidence for each link in the chain.

### Step 7: Generate Synthesis (Synthesis Panel)
1. Go to Synthesis (press `5` or click Synthesis).
2. Generate a comparison table across your collected studies.
3. Detect contradictions in the literature.
4. Generate a literature review section for your honors thesis.
5. Export as Markdown for inclusion in your paper.

### Step 8: Review Overview (Overview Panel)
1. Go to Overview (press `1`).
2. Check total papers and causal chains collected.
3. Verify backend connection status.

---

## Keyboard Shortcuts

| Key | Action |
|-----|--------|
| `1` | Switch to Overview panel |
| `2` | Switch to Pipeline panel |
| `3` | Switch to Search panel |
| `4` | Switch to Tracer panel |
| `5` | Switch to Synthesis panel |
| `S` | Open Settings panel |
| `/` | Focus search input (in Search panel) |
| `R` | Run pipeline (in Pipeline panel) |
| `C` | Copy current output |
| `F` | Toggle Focus Mode |
| `Esc` | Close palettes/modals |
| `Ctrl/Cmd + K` | Open Command Palette |

---

## Troubleshooting

| Problem | Solution |
|---------|----------|
| "Server not connected" | Start the FastAPI backend on port 8000 |
| Can't change Temperature/Model settings | Go to Settings panel, click the field, type new value, press Enter |
| Max Tokens/Timeout/buttons not visible | Scroll down in the Settings panel |
| AI endpoint test fails | Verify the LLM endpoint is running at the configured Base URL |
| App won't launch | Double-check the desktop shortcut exists; try running from terminal |
| No search results | Ensure papers have been collected via the Pipeline panel first |

---

## File Locations

- **Desktop shortcut:** `C:\Users\malex\OneDrive\Desktop\Mechanotransduction Workbench.lnk`
- **Backend database:** `./data/mechanotransduction.db` (SQLite)
- **Vector database:** `./data/vectors.db` (sqlite-vec)
- **Backend URL:** `http://127.0.0.1:8000`
- **API docs:** `http://127.0.0.1:8000/docs`

---

## Version

Mechanotransduction Workbench v0.1.0 — FastAPI backend + WinUI3 desktop client
