---
target: mechanotransduction_workbench/interface/static/index.html
total_score: 21
max_score: 40
na_heuristics: 
p0_count: 0
p1_count: 2
timestamp: 2026-11-18T16-55-42Z
slug: transduction-workbench-interface-static-index-html
---
# Combined Design Critique Report — Mechanotransduction Workbench (index.html)

## Design Health Score
Total: 21/40 — Acceptable

| # | Heuristic | Score | Key Issue |
|---|-----------|-------|-----------|
| 1 | Visibility of System Status | 2 | Partial feedback; SSE 404s cascade into UI TypeErrors, no aria announcements |
| 2 | Match Between System and Real World | 2 | Placeholder copy breaks domain fit ("Loopback AI Copilot", etc.) |
| 3 | User Control and Freedom | 2 | "Clear Everything" one-click destructive, no undo/confirmation |
| 4 | Consistency and Standards | 3 | Design system tokens consistent; header h1 competes with view titles |
| 5 | Error Prevention | 2 | No confirmation before destructive actions; no retry/backoff |
| 6 | Recognition Rather Than Recall | 2 | Command palette only discoverable via ⌘K; disabled search with no helper text |
| 7 | Flexibility and Efficiency | 3 | 1-5 shortcuts, ⌘K palette; shortcut overlaps risk accidental invocation |
| 8 | Aesthetic and Minimalist Design | 2 | Calm palette, single accent; sidebar metrics compete with navigation |
| 9 | Error Recognition, Diagnosis, and Recovery | 2 | /api/health 404 cascades into UI TypeError; no inline validation |
| 10 | Help and Documentation | 1 | Empty dashboard, no first-step CTA, no glossary, no onboarding |

## Design Specificity Verdict
The design system (DESIGN.md) is product-specific: dark slate laboratory feel, single cyan accent, pathway-node styling, status dots. But the implemented HTML contains generic placeholder copy ("Loopback AI Copilot", "Project Baseline Reference Status", "Computation Sandbox Active") that reads as AI slop leftovers.

Detector findings: 5 findings — 3x overused-font (genuine), 1x gray-on-color (false positive), 1x flat-type-hierarchy (false positive).

## Priority Issues
P1: Search button disabled with no helper text
P1: Clear Everything one-click destructive, no undo
P2: ⌘K shortcut overlaps with panel shortcuts
P2: Pipeline config editable while running
P3: Text-size slider mutates root font-size, no guardrails
P3: Voice button display:none when unsupported

## Persona Red Flags
Alex (power user): Shortcut overlap risk; no repeat pipeline; config editable mid-run; Clear Everything wipes session state
Jordan (first-timer): Empty dashboard, no first-step CTA; disabled search button; tracer dropdowns need domain knowledge; command palette undiscoverable
Sam (accessibility): No skip-to-content; invisible focus rings on custom buttons; voice button hidden when unsupported; no aria announcements

## Persona Red Flags (continued)
No skip-to-content link; custom role=button cards may have invisible focus rings; voice button display:none when unsupported; SSE status changes with no aria announcement; filter chips convey active state only via border (no aria-pressed).

## Minor Observations
Header h1 competes with view titles; sidebar metrics outweigh navigation; placeholder copy throughout; no retry/backoff on fetch; synthesis buttons disabled with no explanation; LocalStorage autosave no quota warning; animate-pulse not defined in styles.css.

## Questions to Consider
1. What if the primary action were more prominent?
2. What if empty states showed data (sample study + pre-built pathway trace)?
3. Should placeholder copy be replaced with domain-appropriate copy?

End of report.
