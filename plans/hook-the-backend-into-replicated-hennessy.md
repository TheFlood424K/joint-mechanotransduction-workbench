# Plan: Hook Backend into Root index.html (Gemini UI Design)

## Context

The user has a Gemini-designed root `index.html` at `C:\Users\malex\joint-mechanotransduction-workbench\index.html` that serves as a visual/design base. This file is an incomplete HTML shell (64 lines, truncated at `<main>`) with a header, sidebar navigation with phase-based tabs (overview, phase1-4, copilot), and workspace metrics.

The fully functional Mechanotransduction Workbench lives in `mechanotransduction_workbench/interface/static/` with a complete modular ES6 dashboard (6 panels: overview, pipeline, search, tracer, synthesis, settings), 50+ FastAPI endpoints, and all supporting JavaScript.

**Goal**: Extend the root `index.html` to include the main content area, panel containers, and all the JavaScript module imports from the existing static directory, so the backend is fully hooked into the Gemini-designed UI shell. The root index.html will become the primary entry point, styled with the Gemini design aesthetic, backed by the existing FastAPI backend.

## Implementation Approach

### Step 1: Complete the Root index.html Structure

Extend the root `index.html` to include:
- Close the `<main>` tag properly with all 6 panel containers (`overview-content`, `pipeline-content`, `search-content`, `tracer-content`, `synthesis-content`, `settings-content`)
- Use the Gemini design's phase-based tab naming but map to existing panel content
- Add the `command-palette`, `focus-mode-toggle`, and `toast-container` elements
- Add `<script type="module" src="/static/app.js"></script>` at the end of body

**Key decision**: The Gemini sidebar uses `switchTab('overview')`, `switchTab('phase1')`, etc. We will keep these as the nav button labels and onclick handlers, but wire `switchTab()` to the existing `App.showView()` system. We'll map:
- `overview` → overview panel (existing)
- `phase1` → pipeline panel (literature mining matches Phase 1)
- `phase2` → search panel (target profiling matches Phase 2)
- `phase3` → tracer panel (pathway analysis matches Phase 3)
- `phase4` → synthesis panel (manuscript hub matches Phase 4)
- `copilot` → settings panel (fallback)

### Step 2: Add switchTab() Function

Add an inline `<script>` block (before the module import) that defines `switchTab(viewName)`:
```javascript
function switchTab(viewName) {
    // Map Gemini phase tabs to existing panel names
    const tabMap = {
        'overview': 'overview',
        'phase1': 'pipeline',
        'phase2': 'search',
        'phase3': 'tracer',
        'phase4': 'synthesis',
        'copilot': 'settings'
    };
    const panel = tabMap[viewName] || viewName;
    window.App && window.App.showView(panel);
}
```

### Step 3: Update App Navigation in app.js

The existing `app.js` calls `setupNavigation()` which binds click events to `.nav-btn[data-view]` elements. The Gemini sidebar uses `onclick="switchTab('...')"` instead. Two options:

**Option A (Preferred)**: Keep the Gemini inline onclick handlers, and make `switchTab()` call `App.showView()`. The existing `setupNavigation()` will also work since it binds to `.nav-btn` elements. We need to update `data-view` attributes on the Gemini nav buttons to match (e.g., `data-view="pipeline"` for the phase1 button).

**Option B**: Replace inline onclick with addEventListener in app.js

We'll go with **Option A** - it's simpler and the inline handlers are already in the Gemini HTML. We just need to update the `data-view` attributes to match our internal panel names, and the existing `setupNavigation()` + `switchTab()` will both work.

### Step 4: Verify FastAPI Serves Root index.html

The existing `main.py` serves `index.html` at `/` via `StaticFiles` or `FileResponse`. Since we're placing the file at the repo root, we need to ensure FastAPI serves it. The current setup in `main.py` likely mounts `interface/static/` as static files. We need to either:
- Copy the root `index.html` to `interface/static/index.html`, OR
- Add a route in `main.py` to serve the root `index.html`

**Decision**: Copy the completed root `index.html` to `interface/static/index.html` so FastAPI serves it automatically via the existing static file mount.

### Step 5: Serve JS Modules from Root

The root index.html references `app.js` which imports from `./state.js`, `./panels/pipeline.js`, etc. When served from `/static/`, these relative paths resolve correctly. We'll use `<script type="module" src="/static/app.js"></script>` in the root index.html (after copying to static dir).

## Critical Files

| Action | File | Description |
|--------|------|-------------|
| **Complete** | `index.html` (root) | Add main content area, panel containers, script imports, switchTab function |
| **Copy** | `index.html` → `interface/static/index.html` | Deploy the completed HTML |
| **Verify** | `interface/static/app.js` | Ensure navigation binds correctly with new sidebar structure |
| **Verify** | `interface/main.py` | Confirm `/` route serves index.html |

## Files NOT Modified (Reused As-Is)

All of these already work and will be reused without changes:
- `interface/static/app.js` - Main app logic (with event binding fixes already applied)
- `interface/static/api.js` - All 50+ backend API calls
- `interface/static/state.js` - Global state management
- `interface/static/storage.js` - localStorage persistence
- `interface/static/ui.js` - UI utilities (toasts, modals, settings)
- `interface/static/voice.js` - Voice input
- `interface/static/shortcuts.js` - Keyboard shortcuts
- `interface/static/styles.css` - Custom styles
- `interface/static/panels/*.js` - All 6 panel modules (overview, pipeline, search, tracer, synthesis)
- All backend routes in `interface/routes/*.py`
- `interface/main.py` - FastAPI app

## Verification

1. **Server starts**: `uv run uvicorn mechanotransduction_workbench.interface.main:app --reload --host 127.0.0.1 --port 8000`
2. **Root index.html loads**: Open `http://127.0.0.1:8000/` in browser
3. **Navigation works**: Click each sidebar button (Timeline & Progress, Phase I-IV, Copilot) - should switch views
4. **All panels render**: Each panel should show its content (pipeline config, search input, tracer steps, synthesis workbench)
5. **Buttons functional**: After clicking a panel, all buttons within it should work (run pipeline, search, add tracer step, generate synthesis, etc.)
6. **Keyboard shortcuts**: `1-5`, `S`, `/`, `R`, `C`, `F`, `Esc`, `Ctrl+K` should work
7. **Voice input**: Microphone buttons should appear and be clickable
8. **API integration**: Dashboard should show real stats (papers count, chains count, etc.)
9. **Tests pass**: `uv run pytest -v` → 121 passed