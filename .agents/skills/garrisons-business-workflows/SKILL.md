---
name: garrisons-business-workflows
description: "Use when asked to change site progress, material approval, inventory registration, attendance, leave, or payroll workflow behavior in Garrisons."
---

# Garrisons Business Workflows

Apply the shared [repository instructions](../../../AGENTS.md) first.

1. Start at [accepted scope](../../../docs/ACCEPTED_SCOPE.md) and follow the owning service. Identify allowed transitions, revision, next actor, evidence, notification and accounting effects.
2. Preserve independent QS and engineer review where required. Keep material stages frozen with distinct decision makers and fulfillment gated. Inventory registration posts a single receipt effect.
3. Keep historical attendance evidence and locked payroll immutable. Follow approved business inputs for thresholds, employment, pay and leave. Identify unapproved decisions separately from engineering failures.

## Verification

Run focused backend tests for the changed owner, for example `tests/test_supervisor_updates.py tests/test_inventory.py tests/test_site_attendance.py`. Verify terminal, stale, cross-scope, replay and return/correction outcomes.
