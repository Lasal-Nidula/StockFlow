"""Business and tenant field extensions.

Revision ID: 20261213_0100
Revises: 20261212_1200
Create Date: """ + datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%d_%H%M") + """"

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "20261213_0100"
down_revision = "20261212_1200"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Add business fields to tenant table
    op.add_column("tenant", sa.Column("business_type", sa.String(length=100), nullable=True))
    op.add_column("tenant", sa.Column("contact_phone", sa.String(length=32), nullable=True))
    op.add_column(
        "tenant",
        sa.Column(
            "business_address",
            sa.JSON(),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
    )
    op.add_column("tenant", sa.Column("website", sa.String(length=255), nullable=True))

    # Create index for business type filtering
    op.create_index(
        op.f("ix_tenant_business_type"), "tenant", ["business_type"]
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_tenant_business_type"), table_name="tenant")
    op.drop_column("tenant", "website")
    op.drop_column("tenant", "business_address")
    op.drop_column("tenant", "contact_phone")
    op.drop_column("tenant", "business_type")
