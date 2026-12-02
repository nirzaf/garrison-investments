"""Extend the existing passkey-confirmed command journal for recovery."""

from alembic import op

revision = "202605310122"
down_revision = "202605310121"
branch_labels = None
depends_on = None

_KINDS = (
    "'create_business_account', 'set_account_state', 'unlock_account', 'change_business_role', "
    "'change_project_membership', 'request_account_recovery', 'revoke_business_session', "
    "'update_safe_setting', 'retry_safe_job', 'bulk_account_lifecycle'"
)
_EVENTS = (
    "'planned', 'proof_issued', 'proof_denied', 'executed', 'replayed', 'rejected', "
    "'delivery_updated'"
)


def upgrade() -> None:
    op.drop_constraint(
        op.f("ck_support_admin_commands_command_kind"), "support_admin_commands", type_="check"
    )
    op.create_check_constraint(
        "command_kind",
        "support_admin_commands",
        f"command_kind IN ({_KINDS}, 'recovery_operation')",
    )
    op.drop_constraint(
        op.f("ck_support_admin_command_events_event"), "support_admin_command_events", type_="check"
    )
    op.create_check_constraint(
        "event", "support_admin_command_events", f"event IN ({_EVENTS}, 'recovery_claimed')"
    )


def downgrade() -> None:
    # Retain recovery command history. PostgreSQL rejects this downgrade if it exists.
    op.drop_constraint(
        op.f("ck_support_admin_command_events_event"), "support_admin_command_events", type_="check"
    )
    op.create_check_constraint("event", "support_admin_command_events", f"event IN ({_EVENTS})")
    op.drop_constraint(
        op.f("ck_support_admin_commands_command_kind"), "support_admin_commands", type_="check"
    )
    op.create_check_constraint(
        "command_kind", "support_admin_commands", f"command_kind IN ({_KINDS})"
    )
