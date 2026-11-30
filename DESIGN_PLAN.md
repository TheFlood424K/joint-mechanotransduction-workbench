# Mechanotransduction Workbench - Design Plan

## Subject & Audience
**Subject**: Mechanotransduction research - how mechanical forces (fluid shear, compression, stretch) activate ion channels (PIEZO1, TRPV4) → intracellular signaling (Ca²⁺, MAPK) → transcription factors (NF-κB) → inflammatory cytokines (IL-6, TNF-α) in joint diseases.

**Primary User**: AuDHD biomedical researcher with severe Rheumatoid Arthritis in hands
- Ultra-low physical strain: minimal keystrokes/clicks, large targets (48px+)
- High predictability: fixed layout, literal labels, explicit state
- Low sensory load: calm palette, reduced motion, dark/light themes

---

## Color System (Domain-Inspired)

Not generic "slate/cyan" - colors drawn from the biology:

| Token | Hex | Role | Domain Origin |
|-------|-----|------|---------------|
| `bg-deep` | `#04080F` | Primary background | Deep tissue / synovial fluid darkness |
| `bg-elevated` | `#0C1422` | Cards, panels | Cartilage matrix density |
| `bg-surface` | `#141D2E` | Inputs, modals | Subchondral bone interface |
| `fg-primary` | `#E8EDF2` | Primary text | Healthy tissue clarity |
| `fg-muted` | `#6B7A8C` | Secondary text | Degenerated tissue haze |
| `accent-channel` | `#00D4AA` | PIEZO/TRP channels | Channel open state (teal-green) |
| `accent-signal` | `#FF6B4A` | Ca²⁺/NF-κB signaling | Calcium flux / inflammatory heat |
| `accent-output` | `#F5C04C` | Cytokine outputs | IL-6/TNF golden biomarkers |
| `accent-structure` | `#5B8DEF` | Structural elements | Collagen organization |
| `border-subtle` | `#1E2A3A` | Hairlines | Tissue boundaries |
| `border-focus` | `#00D4AA` | Focus rings | Channel activation |
| `status-idle` | `#5B8DEF` | Idle/ready | Baseline physiology |
| `status-running` | `#00D4AA` | Active pipeline | Channel open |
| `status-done` | `#22C55E` | Complete | Homeostasis restored |
| `status-error` | `#EF4444` | Error | Pathology |

**No** warm cream, no acid green, no terracotta. These colors exist in the mechanobiology literature.

---

## Typography

**Single family**: `IBM Plex Sans` - technical, legible, distinct from Inter/Roboto defaults. Used at NASA, CERN, scientific computing.
- **Mono**: `IBM Plex Mono` for data, codes, PMIDs, sequences

**Scale** (clamped, fluid):
- `--text-xs`: 12px / 1.5
- `--text-sm`: 13px / 1.5
- `--text-base`: 15px / 1.6
- `--text-lg`: 17px / 1.6
- `--text-xl`: 20px / 1.5
- `--text-2xl`: 24px / 1.4
- `--text-3xl`: 30px / 1.3

No all-caps labels. No spaced em-dashes. No numbered markers unless content is truly sequential (the 4-phase roadmap IS sequential).

---

## Layout Concept

**Fixed three-zone layout** (never reflows):

```
┌─────────────────────────────────────────────────────────────┐
│  HEADER (60px fixed)                                        │
│  [Logo]  Joint Mechanotransduction Workbench   [Date/Phase] │
├────────────────────┬────────────────────────────────────────┤
│  SIDEBAR (280px)   │  MAIN (flex-1)                          │
│  fixed, sticky     │  [Panel Content]                        │
│                    │                                         │
│  NAV (5 panels)    │  Each panel = single focused task      │
│  METRICS (live)    │  No cards, no grids, no dashboards     │
│  PRESETS           │                                         │
└────────────────────┴────────────────────────────────────────┘
```

**Alignment**: Left-aligned content throughout. Center only for truly centered things (empty states, modals).

**Spacing system**: 4px base unit. `--space-1`=4, `--space-2`=8, `--space-3`=12, `--space-4`=16, `--space-6`=24, `--space-8`=32, `--space-12`=48.

---

## Panel-Specific Design

### 1. Overview (Timeline & Progress) - DEFAULT VIEW
**Purpose**: Roadmap visibility, project health at a glance
- 4-phase milestone strip (sequential → numbered markers justified)
- Current phase detail with progress bar
- 4 stat tiles: Papers / Chains / Channels / Cytokines
- Recent activity log (last 5 actions)

### 2. Pipeline Controller
**Purpose**: Run literature ingestion
- Config: queries textarea (voice), max results, source checkboxes
- Progress: papers current/total, chains count, progress bar, current paper name
- Live log: terminal-style, auto-scroll toggle, copy/clear
- Summary cards on complete (no confetti)

### 3. Vector Search & Discovery
**Purpose**: Semantic search across papers/chains
- Search input with voice + autocomplete datalist (200+ terms)
- Type selector: Papers | Chains
- Filter chips: Cell Type / Disease / Channel (toggle, multi-select)
- Results: list with similarity %, PMID, channels, cytokines badges
- History: recent searches as chips

### 4. Causal Chain Tracer
**Purpose**: Build mechanistic pathways step-by-step
- Vertical pathway builder (gravity = signal flow)
- Each step: icon + label + dropdown/select + validate button + evidence chips
- Connection lines between steps (SVG, not CSS borders)
- Templates: 3 quick-start pathways as preset buttons
- Save/load presets

### 5. Synthesis Workbench
**Purpose**: Generate analysis outputs
- Paper selector: checklist with chain count, year, cell type badges
- Mode tabs: Comparison Table | Contradictions | Literature Review
- Focus inputs: channels, cytokines (comma-separated, with datalist)
- Output: markdown render with copy/download/view-toggle

---

## Interaction Principles

1. **Voice-first**: Every text input has mic button (Web Speech API), never hidden - shows disabled state if unsupported
2. **Keyboard-only**: All actions via 1-key shortcuts (1-5, /, R, C, F, V, N, G, X, Esc), visible in command palette
3. **No hover secrets**: All info visible at rest
4. **Explicit state**: Every async action shows Idle/Running/Success/Error badge
5. **Autosave**: localStorage for all inputs, presets, history, view preference
6. **Focus mode**: Single panel full-width (hides sidebar), toggle with `F`
7. **Reduced motion**: Respects `prefers-reduced-motion`, toggle in settings

---

## Motion (Restrained)

- **One** page-load fade-in (200ms) on main content
- **One** panel-switch cross-fade (150ms)
- Progress bar width animation (300ms ease-out)
- Voice button pulse while listening
- NO hover lifts, NO card stagger, NO skeleton loaders

---

## Accessibility Floor

- 48px minimum touch targets
- 4.5:1 contrast (WCAG AA) on all text
- Visible focus rings (2px accent-channel)
- ARIA labels on all icon buttons
- Live regions for status changes
- Screen reader logical order

---

## Review Against Generic Defaults

| Default Pattern | Our Choice | Reason |
|-----------------|------------|--------|
| Slate/cyan SaaS palette | Domain biology palette (teal/amber/coral/blue) | Colors mean something in mechanobiology |
| Inter font | IBM Plex Sans | Technical heritage, distinct from generic |
| Rounded cards grid | Fixed 3-zone layout, no cards | Predictable, no reflow, AuDHD-friendly |
| Numbered steps everywhere | Only roadmap is numbered | Only truly sequential content |
| All-caps eyebrow labels | None | Literal labels only |
| Hover-reveal info | All info visible | No hidden state, motor impairment |
| Skeleton loaders | Explicit "Loading..." text | Predictable, no motion surprise |
| Gradient washes | Flat domain colors | No decoration without meaning |

---

## Next Steps

1. Implement CSS custom properties for full token system
2. Replace Tailwind utility classes with semantic tokens where it clarifies intent
3. Build panel HTML with semantic structure (not div soup)
4. Ensure all interactive elements meet 48px target
5. Test with `prefers-reduced-motion` and voice input fallback