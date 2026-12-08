# inventory_items

Inventory catalog, units, thresholds, unit cost, and optional supplier.

[Schema index](README.md) · [SQLAlchemy model](../../backend/app/models/inventory.py)

## Columns

| Column | PostgreSQL type | Nullable | Server default |
| --- | --- | --- | --- |
| `id` | `uuid` | No | `uuid_generate_v4()` |
| `name` | `varchar(180)` | No | — |
| `item_code` | `varchar(60)` | Yes | — |
| `category` | `varchar(80)` | No | — |
| `item_type` | `varchar(30)` | No | — |
| `unit` | `varchar(20)` | No | — |
| `minimum_stock` | `numeric(14, 3)` | No | `0` |
| `reorder_level` | `numeric(14, 3)` | No | `0` |
| `unit_cost` | `numeric(14, 2)` | Yes | — |
| `supplier_id` | `uuid` | Yes | — |
| `is_active` | `boolean` | No | `true` |
| `created_at` | `timestamptz` | No | `now()` |
| `updated_at` | `timestamptz` | No | `now()` |
| `deleted_at` | `timestamptz` | Yes | — |

## Keys and constraints

| Constraint | Rule |
| --- | --- |
| `pk_inventory_items` | `PRIMARY KEY (id)` |

## Foreign keys

| Constraint | Local columns | Referenced columns | On delete |
| --- | --- | --- | --- |
| `fk_inventory_items_supplier_id_suppliers` | `(supplier_id)` | [`suppliers(id)`](suppliers.md) | `SET NULL` |

## Indexes

| Index | Method | Keys | Unique | Predicate |
| --- | --- | --- | --- | --- |
| `idx_inventory_items_category` | `btree` | `category` | No | — |
| `idx_inventory_items_type` | `btree` | `item_type` | No | — |
| `uq_inventory_items_code_active` | `btree` | `item_code` | Yes | `((item_code IS NOT NULL) AND (deleted_at IS NULL))` |

## Catalogue workspace

The Inventory Catalogue Manager uses `inventory:catalogue:read` and
`inventory:catalogue:manage` through the dedicated `/inventory/catalogue`
workspace and `/api/v1/inventory/catalogue/*` routes. The response is a
non-financial projection and never includes `unit_cost`; supplier selection
returns only active supplier IDs and names. Item creation stores unknown cost
as `NULL`, not zero. Codes use the existing partial unique index.

Updates and lifecycle changes lock the item row and require its current
`updated_at`. Items referenced by stock, assets, movements, material requests,
or confirmed registrations cannot have their unit changed or be archived.
Archive is a soft delete, preserving the item row and transaction history.
These routes add no database columns, indexes, or migration.
