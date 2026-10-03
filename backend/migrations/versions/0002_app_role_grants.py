"""Least-privileged `app_rw` role; punch and audit_log are insert-only (DE-SEC-06)

Revision ID: 0002
Revises: 0001
Create Date: 2026-09-30
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Tables whose rows must never change once written (DR-01, NFR-SEC-04).
APPEND_ONLY = ("punch", "audit_log")


def upgrade() -> None:
    # The login role (e.g. pointage_app) is created by infra/db/10-app-role.sh and is a
    # member of app_rw. Create the group role here too, so CI/test databases have it.
    op.execute(
        """
        DO $$
        BEGIN
          IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'app_rw') THEN
            CREATE ROLE app_rw NOLOGIN;
          END IF;
        END
        $$;
        """
    )
    op.execute("GRANT USAGE ON SCHEMA public TO app_rw")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO app_rw")
    op.execute("GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO app_rw")
    op.execute("REVOKE ALL ON alembic_version FROM app_rw")
    for table in APPEND_ONLY:
        op.execute(f"REVOKE UPDATE, DELETE, TRUNCATE ON {table} FROM app_rw")
    # Tables created by later migrations get the same default privileges; later
    # append-only tables must REVOKE explicitly, as above.
    op.execute(
        "ALTER DEFAULT PRIVILEGES IN SCHEMA public "
        "GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO app_rw"
    )
    op.execute(
        "ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT USAGE, SELECT ON SEQUENCES TO app_rw"
    )


def downgrade() -> None:
    op.execute(
        "ALTER DEFAULT PRIVILEGES IN SCHEMA public "
        "REVOKE SELECT, INSERT, UPDATE, DELETE ON TABLES FROM app_rw"
    )
    op.execute(
        "ALTER DEFAULT PRIVILEGES IN SCHEMA public REVOKE USAGE, SELECT ON SEQUENCES FROM app_rw"
    )
    op.execute("REVOKE ALL ON ALL TABLES IN SCHEMA public FROM app_rw")
    op.execute("REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM app_rw")
    op.execute("REVOKE USAGE ON SCHEMA public FROM app_rw")
