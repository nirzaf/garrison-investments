---
name: garrisons-transaction-integrity
description: "Use when asked to change locking, idempotency, money, stock movements, storage cleanup, or transaction ownership in Garrisons."
---

# Garrisons Transaction Integrity

Apply the shared [repository instructions](../../../AGENTS.md) first.

1. Trace the API, service, lock order and commit boundary. Reuse the current row or advisory locks and keep audit and portal events transactional.
2. Read [idempotency.py](../../../backend/app/services/idempotency.py) for immutable upload identity, [document_service.py](../../../backend/app/services/document_service.py) for storage compensation, and [inventory_service.py](../../../backend/app/services/inventory_service.py) for reservation and fulfillment.
3. Preserve Decimal precision and independently approved histories. Distinguish definitive rollback from an uncertain commit before compensating external writes.

## Verification

Use independent PostgreSQL sessions for conflicting requests. Start with backend pytest `tests/test_inventory_accounting.py tests/test_upload_reliability.py` for relevant flows. Require exactly one committed effect and unchanged retained evidence.
