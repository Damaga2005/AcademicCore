---
name: AcademicCore
description: Calm, precise engineering-study workstation for Windows (Qt/PySide6).
status: pointer
canonical: docs/ux/DESIGN-SYSTEM-2026.md
source-of-truth: src/academic_core/ui/theme.py
# Light-theme core tokens, copied from ui/theme.py (LIGHT) on 2026-11-21 for tools that read
# this front matter. If they ever differ from theme.py, theme.py wins.
colors:
  accent: "#3F72A7"
  accent-text: "#2F5A88"
  accent-soft: "#E1E8F1"
  ink: "#111111"
  secondary: "#54585D"
  ground: "#F8F9FA"
  card: "#FFFFFF"
  card-header: "#F4F5F7"
  hairline: "#E3E5E8"
  field: "#F4F5F7"
  control: "#E3E6EC"
  border-control: "#84888D"
---

# Design System: AcademicCore → see `docs/ux/DESIGN-SYSTEM-2026.md`

This file is a **pointer**. It used to describe the «Apple workbench» look (accent
`#007AFF`, Apple neutrals), which was replaced in 2026 (UX audit V-01) and again refined
on 2026-11-20 by the visual-shell spec.

| What | Where |
|---|---|
| Design system (tokens, components, rules) | `docs/ux/DESIGN-SYSTEM-2026.md` |
| Token values actually used | `src/academic_core/ui/theme.py` (`Tokens`, `LIGHT`, `DARK`, `stylesheet`) |
| QML interface (branch `ui/qml-base`): components `ui/qml/Ac*.qml`, tokens through `theme.tokens_qml` | `docs/ux/COMO_SE_TRABAJA_QML.md`, `docs/ux/ESTADO_APP_QML.md` |
| Shell, page header and per-route layout (normative, with deviations D-1…D-12) | `docs/superpowers/specs/2026-11-20-academiccore-sistema-visual-shell-diseno.md` |
| Contrast pairs (WCAG 2.x, 80 pairs × 2 themes) | Annex A of that spec; `tests/test_theme_contrast.py` |
| No literal colours outside `theme.py` | `tests/test_theme_no_hex.py` |
| Icons (Lucide 1.69.0, ISC) | `src/academic_core/resources/icons/lucide/`, `THIRD_PARTY_NOTICES.md` |

The previous content of this file is in git history (last version before this rewrite:
commit `05114c9`).
