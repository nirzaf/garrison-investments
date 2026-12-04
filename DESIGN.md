---
version: alpha
name: Garrisons Construction Internal Portal
colors:
  surface: '#f5f7f8'
  surface-container: '#ffffff'
  surface-container-high: '#f9fafb'
  on-surface: '#111820'
  on-surface-variant: '#4b5563'
  outline: '#818b97'
  outline-variant: '#d8dee4'
  primary: '#0f766e'
  on-primary: '#ffffff'
  primary-container: '#e6f4f1'
  on-primary-container: '#0b5f59'
  error: '#b42318'
  error-container: '#fef2f2'
  on-error-container: '#b91c1c'
typography:
  page-heading:
    fontFamily: Inter, ui-sans-serif, system-ui, sans-serif
    fontSize: 1.5rem
    fontWeight: 600
    lineHeight: 2rem
  body-sm:
    fontFamily: Inter, ui-sans-serif, system-ui, sans-serif
    fontSize: 0.875rem
    lineHeight: 1.25rem
rounded:
  control: 0.5rem
spacing:
  unit: 0.25rem
  table-cell: 0.75rem
  dialog-padding: 1rem
---

# Design System: Garrisons Construction Internal Portal

## Overview

Garrisons is a transactional construction ERP for site and office use. Quiet
surfaces, teal actions, strong labels, and compact registers keep the current
record and its next available action easy to find. The business and technical
portals share a visual language and retain their separate access boundaries.

## Colors

The frontmatter describes the light palette for design tooling. Runtime values
come from the [theme stylesheet](frontend/src/styles/index.css) and
[Tailwind token mapping](frontend/tailwind.config.ts).

| Semantic role | Light | Dark |
| --- | --- | --- |
| Page | `#f5f7f8` | `#0e1317` |
| Sidebar | `#ffffff` | `#111820` |
| Card and input | `#ffffff` | `#171e25` |
| Elevated surface | `#f9fafb` | `#1d2630` |
| Primary text | `#111820` | `#e5e9ed` |
| Secondary text | `#4b5563` | `#a7b0ba` |
| Muted text | `#5d6975` | `#9aa7b4` |
| Link and focus | `#0f766e` | `#5eead4` |
| Control border | `#818b97` | `#667480` |
| Active navigation text and background | `#0b5f59` on `#e6f4f1` | `#8cead9` on `#213d39` |

Primary actions use brand teal `#0f766e` with white text. Status badges and
notices use paired semantic background, text, and border tokens for success,
warning, error, and information. Include a readable status label. Charts
retain units, labels, and distinctions beyond color.

## Typography

Use the Inter-first system stack. Use the existing heading scale, medium or
semibold labels, and readable body and secondary text. Keep comparable numeric
columns tabular and right-aligned. Display units where readers need them.
Use the Tailwind spacing scale and consistent alignment within each surface.

## Layout

Use the established Tailwind breakpoints. Shared register cards switch at
`md` where provided. The main sidebar becomes persistent at `lg`. Keep page
reflow within the viewport and bound scrollable content to its own region.
Aim for 44 CSS px mobile touch targets for primary actions and icon controls.

Target WCAG 2.2 AA. Check both themes, keyboard focus and reading order,
contrast, zoom and reflow, and screen-reader names and status announcements.
## Motion

Honor reduced motion. Use brief motion for state changes and navigation.
Avoid decoration that competes with record content or primary controls.

## Components

- Use shared Button variants and one primary action for the immediate task.
  Keep a visible working or disabled state when an action is unavailable.
- Pair inputs with persistent labels and associate errors with the affected
  fields. Keep valid input through recoverable errors.
- Use shared cards and status badges. Keep borders and modest elevation for
  grouping. Distinguish loading, empty, offline, denied, and error states.
- Keep register headers semantic. Use an existing mobile card layout or a
  named keyboard-accessible scroll region for wide tables.
- Use shared dialogs and drawers with keyboard dismissal, appropriate initial
  focus, and return focus. Keep confirmation for consequential actions.
- Use the existing sidebar, mobile navigation, and breadcrumbs. Show active
  location and authorized actions using the portal's existing contracts.

## Do's and Don'ts

Specify the operational workflow, active role, and real component states.
Use semantic tokens and the existing shared components. Include loading,
recoverable errors, and narrow-screen reflow in each component brief. Use the
[UI refinement guide](docs/UI_UX_REFINEMENT.md) for verification and receipts.
