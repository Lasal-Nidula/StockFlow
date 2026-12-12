"""identity row-level security policies and grants

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-12 10:10:00.000000

"""

from typing import Sequence, Union

from alembic import op

revision: str = "0003"
down_revision: Union[str, Sequence[str], None] = "0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_CURRENT_TENANT = "nullif(current_setting('app.tenant_id', true), '')::uuid"
_CURRENT_USER = "nullif(current_setting('app.user_id', true), '')::uuid"


def upgrade() -> None:
    """Enable RLS and grant least privilege to the runtime role."""
    op.execute(
        f"""
        ALTER TABLE membership ENABLE ROW LEVEL SECURITY;

        CREATE POLICY membership_select ON membership
          FOR SELECT
          USING (
            tenant_id = {_CURRENT_TENANT}
            OR user_id = {_CURRENT_USER}
          );

        CREATE POLICY membership_write ON membership
          FOR ALL
          USING (tenant_id = {_CURRENT_TENANT})
          WITH CHECK (tenant_id = {_CURRENT_TENANT});

        -- invitation is intentionally a platform table: accepting a token is a
        -- pre-authentication flow, so the row must be readable before tenant
        -- context exists. Token lookup is by a high-entropy hash and every other
        -- query filters tenant_id explicitly in the repository.
        ALTER TABLE audit_event ENABLE ROW LEVEL SECURITY;

        CREATE POLICY audit_select ON audit_event
          FOR SELECT
          USING (tenant_id = {_CURRENT_TENANT});

        CREATE POLICY audit_insert ON audit_event
          FOR INSERT
          WITH CHECK (
            tenant_id = {_CURRENT_TENANT}
            OR (tenant_id IS NULL AND action LIKE 'auth.%')
          );
        """
    )

    op.execute(
        """
        DO $$
        BEGIN
          IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'stockflow_app') THEN
            GRANT USAGE ON SCHEMA public TO stockflow_app;
            GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE
              app_user,
              tenant,
              membership,
              invitation,
              auth_session,
              account_token,
              audit_event,
              auth_rate_limit
              TO stockflow_app;
            REVOKE DELETE ON app_user, tenant FROM stockflow_app;
            REVOKE UPDATE, DELETE ON audit_event FROM stockflow_app;
          END IF;
        END
        $$;
        """
    )


def downgrade() -> None:
    """Remove policies and revoke runtime grants."""
    op.execute(
        """
        DROP POLICY IF EXISTS audit_insert ON audit_event;
        DROP POLICY IF EXISTS audit_select ON audit_event;
        DROP POLICY IF EXISTS membership_write ON membership;
        DROP POLICY IF EXISTS membership_select ON membership;

        ALTER TABLE audit_event DISABLE ROW LEVEL SECURITY;
        ALTER TABLE membership DISABLE ROW LEVEL SECURITY;
        """
    )
    op.execute(
        """
        DO $$
        BEGIN
          IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'stockflow_app') THEN
            REVOKE ALL ON TABLE
              app_user,
              tenant,
              membership,
              invitation,
              auth_session,
              account_token,
              audit_event,
              auth_rate_limit
              FROM stockflow_app;
          END IF;
        END
        $$;
        """
    )
