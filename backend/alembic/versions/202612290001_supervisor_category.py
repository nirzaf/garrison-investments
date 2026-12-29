"""Add Supervisor to the site worker categories without changing staff positions."""

from uuid import NAMESPACE_URL, uuid5

import sqlalchemy as sa

from alembic import op

revision = "202612290001"
down_revision = "202612270001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.get_bind().execute(
        sa.text(
            "INSERT INTO hr_positions (id, code, title, site_category) "
            "SELECT :id, 'SUP', 'Supervisor', true WHERE NOT EXISTS "
            "(SELECT 1 FROM hr_positions WHERE id=:id OR upper(code)='SUP' "
            "OR (site_category AND lower(title)='supervisor'))"
        ),
        {"id": uuid5(NAMESPACE_URL, "garrisons:site-category:SUP")},
    )


def downgrade() -> None:
    # Like the other starter positions, this may already have employees assigned.
    pass
