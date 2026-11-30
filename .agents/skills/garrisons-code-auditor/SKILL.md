---
name: garrisons-code-auditor
description: "Use when asked to audit Garrisons code, confirm a reported defect, or assess dead code before removing it."
---

# Garrisons Code Auditor

Apply the shared [repository instructions](../../../AGENTS.md) first.

1. Record the inspected SHA and existing edits. Use the scoped Graphify query in [AGENTS.md](../../../AGENTS.md) as a lead, then confirm imports, routes, registration, scripts and tests with `rg`.
2. Trace the production entry point through the owning service. For dead-code candidates, check React lazy imports, Celery task schedules, CLI registration, deployment references, and older contracts before proposing removal.
3. Reproduce safe functional failures with synthetic fixtures. Report verified findings with path, symbol, impact, and observed evidence. Keep missing evidence distinct from confirmed defects.

## Verification

Run `git diff --check` and trace a candidate with `rg`. A removal requires verified absence of runtime callers and a passing adjacent regression.
