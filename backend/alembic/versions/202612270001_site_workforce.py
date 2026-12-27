"""Classify site workers explicitly, leaving all existing employees unchanged."""

from uuid import NAMESPACE_URL, uuid5

import sqlalchemy as sa

from alembic import op

revision = "202612270001"
down_revision = "202612230001"
branch_labels = None
depends_on = None

TRADES = {
    "MAS": "Mason",
    "HLP": "Helper / Support Worker",
    "LAB": "General Labourer",
    "CAR": "Carpenter",
    "ELE": "Electrician",
    "PLB": "Plumber",
    "PNT": "Painter",
    "STL": "Steel Fixer",
    "WLD": "Welder",
    "TIL": "Tile Worker",
    "SCT": "Scaffolder",
    "OPR": "Equipment Operator",
    "DRV": "Driver",
    "FRM": "Foreman",
}


def upgrade() -> None:
    op.add_column(
        "hr_positions",
        sa.Column("site_category", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.add_column(
        "hr_employees",
        sa.Column("workforce_type", sa.String(20), nullable=False, server_default="staff"),
    )
    op.add_column(
        "hr_employees",
        sa.Column("portal_access_policy", sa.String(20), nullable=False, server_default="eligible"),
    )
    op.create_check_constraint(
        "workforce_access",
        "hr_employees",
        "workforce_type IN ('staff','site_worker') AND "
        "portal_access_policy IN ('eligible','not_permitted') "
        "AND (workforce_type <> 'site_worker' OR portal_access_policy='not_permitted') "
        "AND (portal_access_policy='eligible' OR user_id IS NULL)",
    )
    op.add_column("hr_employee_private", sa.Column("passport_country", sa.String(2)))
    op.add_column("hr_employee_private", sa.Column("passport_expiry", sa.Date()))
    op.add_column("hr_employee_private", sa.Column("worker_remarks_encrypted", sa.Text()))
    op.add_column("hr_employee_private", sa.Column("passport_fingerprint", sa.String(64)))
    op.create_unique_constraint(
        "uq_hr_passport_fingerprint", "hr_employee_private", ["passport_fingerprint"]
    )
    op.execute("CREATE SEQUENCE hr_worker_code_seq")
    for code, title in TRADES.items():
        # Retain positions on downgrade and recognize only our own seeds on re-upgrade.
        seed_id = uuid5(NAMESPACE_URL, f"garrisons:site-category:{code}")
        op.get_bind().execute(
            sa.text("UPDATE hr_positions SET site_category=true WHERE id=:id"), {"id": seed_id}
        )
        op.get_bind().execute(
            sa.text(
                "INSERT INTO hr_positions (id,code,title,site_category) "
                "SELECT :id, CAST(:code AS text),CAST(:title AS text),true WHERE NOT EXISTS "
                "(SELECT 1 FROM hr_positions WHERE id=:id OR upper(code)=:code "
                "OR lower(title)=lower(:title))"
            ),
            {"id": seed_id, "code": code, "title": title},
        )


def downgrade() -> None:
    # Removing the prohibition from an existing worker would permit account provisioning.
    op.execute("""DO $$ BEGIN IF EXISTS (SELECT 1 FROM hr_employees
        WHERE portal_access_policy='not_permitted') THEN
        RAISE EXCEPTION 'Cannot remove active portal restrictions'; END IF; END $$""")
    op.execute("DROP SEQUENCE hr_worker_code_seq")
    for col in (
        "passport_fingerprint",
        "passport_country",
        "passport_expiry",
        "worker_remarks_encrypted",
    ):
        op.drop_column("hr_employee_private", col)
    op.drop_constraint("workforce_access", "hr_employees", type_="check")
    op.drop_column("hr_employees", "portal_access_policy")
    op.drop_column("hr_employees", "workforce_type")
    op.drop_column("hr_positions", "site_category")
