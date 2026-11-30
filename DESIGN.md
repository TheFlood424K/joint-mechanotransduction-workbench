---
name: Mechanotransduction Workbench
description: AI-powered biomedical research workspace for mechanosensitive ion channels and inflammatory pathways
colors:
  bg-primary: "#020617"
  bg-secondary: "#0f172a"
  bg-tertiary: "#1e293b"
  border-primary: "#334155"
  border-secondary: "#475569"
  text-primary: "#f1f5f9"
  text-secondary: "#94a3b8"
  text-muted: "#64748b"
  accent-cyan: "#06b6d4"
  accent-cyan-dim: "#0891b2"
  accent-amber: "#f59e0b"
  accent-purple: "#a855f7"
  accent-green: "#10b981"
  accent-red: "#ef4444"
typography:
  display:
    fontFamily: "Inter, sans-serif"
    fontWeight: 700
    letterSpacing: "tight"
  body:
    fontFamily: "Inter, sans-serif"
    fontWeight: 400
    lineHeight: 1.7
  mono:
    fontFamily: "JetBrains Mono, monospace"
    fontWeight: 400
rounded:
  sm: "4px"
  md: "8px"
  full: "9999px"
spacing:
  sm: "8px"
  md: "16px"
  lg: "24px"
components:
  button-primary:
    backgroundColor: "{colors.accent-cyan}"
    textColor: "#ffffff"
    rounded: "{rounded.md}"
    padding: "12px 24px"
    minHeight: "48px"
  button-primary-hover:
    backgroundColor: "{colors.accent-cyan-dim}"
  button-secondary:
    textColor: "{colors.text-secondary}"
    backgroundColor: "transparent"
    rounded: "{rounded.md}"
    hoverBackgroundColor: "{colors.bg-tertiary}"
  card:
    backgroundColor: "{colors.bg-secondary}"
    borderColor: "{colors.border-primary}"
    rounded: "{rounded.md}"
    padding: "{spacing.md}"
  card-hover:
    borderColor: "{colors.border-secondary}"
    boxShadow: "0 4px 12px rgba(0, 0, 0, 0.2)"
  pathway-node:
    borderColor: "{colors.border-primary}"
    hoverBoxShadow: "0 8px 24px rgba(6, 182, 212, 0.15)"
  progress-bar:
    backgroundColor: "{colors.bg-tertiary}"
    rounded: "{rounded.full}"
  toast:
    position: "fixed top-4 right-4"
---

# Design System: Mechanotransduction Workbench

## Overview

**Creative North Star: "The Steady Bench"**

A calm, low-stimulation laboratory workspace for biomedical research. The design prioritizes predictability, scanability, and accessibility over expression: dark slate surfaces, a single cyan accent used sparingly, Inter for legibility, and JetBrains Mono for data. Every interaction is keyboard-drivable, touch targets meet a 44px minimum, and motion is restrained to respect `prefers-reduced-motion`. The system rejects bright saturated palettes, hover-only affordances, and decorative animation.

**Key Characteristics:**
- Calm muted palette: dark slate backgrounds with desaturated text
- Single accent color (cyan) used on ≤10% of any given screen
- Inter body text at 16px minimum, JetBrains Mono for code/data
- 44px minimum touch targets, 48px for primary actions
- Full keyboard navigation with visible focus rings (2px cyan)
- WCAG AA contrast throughout

## Colors

The palette is anchored in dark slate neutrals with a single cyan accent. Cyan is the only saturated color; its rarity is the point.

### Primary
- **Deep Slate** (#020617): Primary background and terminal canvas; near-black slate that recedes so content stands forward.
- **Slate-900** (#0f172a): Secondary surfaces (sidebar, cards, modals); one step lighter than primary to create subtle layering without shadows.
- **Slate-800** (#1e293b): Tertiary surfaces (inputs, progress bar tracks, even table rows); used for recessed containers.

### Accent (single voice)
- **Cyan-500** (#06b6d4): Primary accent — buttons, focus rings, active pathway nodes, link text, status indicators. Used sparingly.
- **Cyan-600** (#0891b2): Accent hover state; slightly deeper for pressed/hovered interactive elements.

### Neutral
- **Slate-100** (#f1f5f9): Primary text on dark backgrounds; maximum legibility.
- **Slate-400** (#94a3b8): Secondary text, captions, muted labels.
- **Slate-500** (#64748b): Muted text, placeholder text, disabled states.
- **Slate-600** (#334155): Primary borders and dividers; subtle separation between surfaces.
- **Slate-500** (#475569): Secondary borders, hover border states.

### Semantic (status & feedback)
- **Amber-500** (#f59e0b): Connecting / in-progress / warning states (status dots, alert text).
- **Purple-500** (#a855f7): Calculated values, model outputs, synthesized results.
- **Emerald-500** (#10b981): Connected / success / validated states (status dots, validated pathway nodes).
- **Red-500** (#ef4444): Error / disconnected / missing states (error text, missing pathway nodes).

**The One Voice Rule.** The cyan accent is used on ≤10% of any given screen. Its rarity is the point — when everything competes for attention, nothing does.

## Typography

**Display Font:** Inter (with system sans-serif fallback)
**Body Font:** Inter (with system sans-serif fallback)
**Label/Mono Font:** JetBrains Mono (with system monospace fallback)

**Character:** Inter is a neutral, highly legible sans-serif chosen for long-form reading of scientific content. JetBrains Mono provides clear distinction for code, data values, and terminal output. The pairing is restrained and functional — no decorative display faces, no all-caps body text.

### Hierarchy
- **Display** (700, tracking-tight): Page titles and section headings. Appears in the header and view titles.
- **Body** (400, line-height 1.7): Primary reading text; 16px minimum font size; max line length ~65–75ch where applicable.
- **Mono** (400): Code, data values, timestamps, terminal output, statistics readouts.
- **Caption** (400, slate-400): Labels, footnotes, secondary metadata; smaller and desaturated.

**The Legibility Rule.** Body text never drops below 16px. Line length is constrained to ~65–75 characters for readable scientific prose.

## Layout

A fixed 5-panel application shell: a top header (logo + status), a left sidebar (navigation + metrics), and a main content area that swaps between views (Overview, Pipeline, Search, Tracer, Synthesis, Settings). Views toggle via `view-hidden` / `view-visible` classes with a fade-in transition. The sidebar collapses on mobile; Focus Mode hides it entirely and expands main to full width. Breakpoints follow Tailwind conventions (`lg:` at 1024px for the sidebar transition). Spacing uses an 8px base unit (sm: 8px, md: 16px, lg: 24px) applied consistently through padding, gap, and margin utilities.

## Elevation & Depth

The system is flat by default — no systematic shadow scale. Depth is conveyed through tonal layering: bg-primary (#020617) → bg-secondary (#0f172a) → bg-tertiary (#1e293b), each one step lighter. Shadows appear only as state responses: pathway nodes lift on hover (`box-shadow: 0 8px 24px rgba(6, 182, 212, 0.15)`), and cards gain a subtle shadow on hover (`0 4px 12px rgba(0, 0, 0, 0.2)`). Focus rings (2px cyan, 2px offset) provide the primary interactive depth cue.

**The Flat-By-Default Rule.** Surfaces are flat at rest. Shadows appear only as a response to state (hover, elevation, focus).

## Shapes

Corners are gently curved, never sharp, never pill-shaped except where function demands it. Scrollbar thumbs use 4px radius; buttons, cards, and pathway nodes use 8px; progress bars and status dots use full radius (9999px). Borders are 1px slate-600 (#334155), subtle and desaturated. Pathway connection lines are 2px dashed slate-600 that solidify to cyan when active.

## Components

### Buttons
- **Shape:** Gently curved corners (8px)
- **Primary:** Cyan-500 background, white text, 12px 24px padding, min-height 48px; hover deepens to cyan-600
- **Secondary / Ghost:** Transparent background, slate-400 text, hover fills with slate-800/50; border none
- **Hover / Focus:** 2px cyan focus ring with 2px offset; all interactive states use visible focus rings

### Cards / Containers
- **Corner Style:** 8px radius
- **Background:** Slate-900 (#0f172a) with 1px slate-600 border
- **Shadow Strategy:** Flat at rest; subtle hover shadow (0 4px 12px rgba(0,0,0,0.2))
- **Border:** 1px slate-600; deepens to slate-500 on hover
- **Internal Padding:** 16px (spacing.md)

### Inputs / Fields
- **Style:** Slate-800 background, 1px slate-600 border, 8px radius
- **Focus:** 2px cyan focus ring, 2px offset
- **Error / Disabled:** Red-500 border for errors; slate-500 text and reduced opacity for disabled

### Navigation
- **Style:** Sidebar list with 2.5px vertical padding, 3px horizontal padding, 8px radius; active state uses slate-800 background with cyan-400 text; inactive uses slate-400 text on transparent
- **Typography:** text-sm, font-medium for active; text-sm for inactive
- **States:** Hover deepens background to slate-800/50; focus ring visible

### Pathway Nodes
- **Style:** Rounded nodes (8px) with 1px border; default slate-600 border
- **Active:** Cyan border with cyan glow (0 8px 24px rgba(6, 182, 212, 0.15)); lift transform
- **Validated:** Emerald-500 border, emerald background at 10% opacity
- **Missing:** Red-500 border, red background at 10% opacity, 60% opacity overall

### Toast Notifications
- **Position:** Fixed top-right (top-4, right-4), z-index 50
- **Style:** Slide-in animation, pointer-events auto
- **Semantic colors:** Cyan for info, green for success, amber for warning, red for error

### Progress Bar
- **Style:** Full radius (9999px), slate-800 track
- **Fill:** Linear gradient cyan-500 → purple-500
- **Transition:** Width animates over 0.3s ease-out

### Status Dots
- **Style:** 8px circle, 50% border-radius
- **Connected:** Emerald-500 with box-shadow glow
- **Connecting:** Amber-500 with pulse-subtle animation
- **Disconnected:** Red-500

## Do's and Don'ts

### Do:
- **Do** use cyan (#06b6d4) as the single accent, on ≤10% of any screen.
- **Do** keep body text at 16px minimum with Inter; use JetBrains Mono for data and code.
- **Do** provide 44px minimum touch targets (48px for primary actions).
- **Do** show visible 2px cyan focus rings on all interactive elements.
- **Do** respect `prefers-reduced-motion` by collapsing all animation to 0.01ms.
- **Do** use tonal layering (slate-950 → slate-900 → slate-800) for depth instead of shadows.

### Don't:
- **Don't** add a second saturated accent color; cyan is the only voice.
- **Don't** use hover-only affordances — all critical actions must be keyboard-reachable.
- **Don't** use decorative animation; motion is functional only (fade-in, slide-in, pulse-subtle for status).
- **Don't** drop below WCAG AA contrast on text-over-background pairs.