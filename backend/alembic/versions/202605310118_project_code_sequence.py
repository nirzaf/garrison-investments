"""Allocate new project codes without depending on the project count."""

from alembic import op

revision = "202605310118"
down_revision = "202605310117"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("LOCK TABLE projects IN SHARE ROW EXCLUSIVE MODE")
    op.execute(
        "CREATE SEQUENCE project_code_seq AS bigint INCREMENT 1 MINVALUE 1 "
        "MAXVALUE 9999999999999999 NO CYCLE"
    )
    op.execute(
        """
        DO $$
        DECLARE next_code bigint;
        BEGIN
            SELECT greatest(
                count(*) + 1,
                coalesce(max(
                    substring(code from '^[[:alnum:]]{1,3}-([0-9]{4,16})$')::bigint
                ), 0) + 1
            ) INTO next_code FROM projects;
            IF next_code > 9999999999999999 THEN
                RAISE EXCEPTION 'Historical projects exhaust the project code sequence';
            END IF;
            PERFORM setval('project_code_seq', next_code, false);
        END $$;
        """
    )


def downgrade() -> None:
    raise RuntimeError("Keep the project code allocator during application rollback.")
