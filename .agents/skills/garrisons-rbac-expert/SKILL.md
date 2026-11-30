---
name: garrisons-rbac-expert
description: "Use when asked to change roles, account visibility, project membership, or approval eligibility in Garrisons."
---

# Garrisons RBAC Expert

Apply the shared [repository instructions](../../../AGENTS.md) first.

1. Read [role rules](../../../docs/ROLES_AND_PERMISSIONS.md) and the relevant [business decisions](../../../docs/BUSINESS-ROLE-DECISIONS.md). Compare effective grants in [permissions.py](../../../backend/app/utils/permissions.py) with the independent fixture.
2. Follow [authorization.py](../../../backend/app/services/authorization.py) from route checks to membership, current actor and resource filtering. Check search, count, detail, downloads, exports, outbox and UI action projections.
3. Trace [approval_service.py](../../../backend/app/services/approval_service.py) for current role, frozen assignments, revision, independent actors and delegation. Preserve the technical Super Admin boundary and financial masking.

## Verification

Run backend pytest for `tests/test_permissions.py tests/test_authorization_matrix.py tests/test_role_scope_guards.py`. Require allowed and denied synthetic cases for cross-project access, revoked membership and self-decision.
