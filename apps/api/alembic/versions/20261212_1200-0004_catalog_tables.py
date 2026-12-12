"""Phase 2 catalogue, warehouse, and supplier tables

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-12 12:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0004"
down_revision: Union[str, Sequence[str], None] = "0003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_CURRENT_TENANT = "nullif(current_setting('app.tenant_id', true), '')::uuid"

_TENANT_TABLES = (
    "unit_of_measure",
    "category",
    "product",
    "product_variant",
    "warehouse",
    "storage_location",
    "supplier",
    "supplier_contact",
)


def _timestamps() -> list[sa.Column]:
    return [
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    ]


def _tenant_column() -> sa.Column:
    return sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False)


def upgrade() -> None:
    """Create Phase 2 tables, indexes, RLS policies, and runtime grants."""
    op.create_table(
        "unit_of_measure",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        _tenant_column(),
        sa.Column("code", postgresql.CITEXT(), nullable=False),
        sa.Column("name", sa.String(length=80), nullable=False),
        sa.Column("allows_fraction", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        *_timestamps(),
        sa.ForeignKeyConstraint(
            ["tenant_id"],
            ["tenant.id"],
            name="fk_unit_of_measure_tenant_id_tenant",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_unit_of_measure"),
        sa.UniqueConstraint("tenant_id", "code", name="uq_unit_of_measure_tenant_code"),
    )
    op.create_index("ix_unit_of_measure_tenant_id", "unit_of_measure", ["tenant_id"])

    op.create_table(
        "category",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        _tenant_column(),
        sa.Column("parent_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("slug", postgresql.CITEXT(), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=16), server_default="active", nullable=False),
        sa.Column("sort_order", sa.Integer(), server_default="0", nullable=False),
        *_timestamps(),
        sa.CheckConstraint(
            "status IN ('active', 'archived')",
            name="ck_category_status",
        ),
        sa.ForeignKeyConstraint(
            ["parent_id"],
            ["category.id"],
            name="fk_category_parent_id_category",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"],
            ["tenant.id"],
            name="fk_category_tenant_id_tenant",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_category"),
        sa.UniqueConstraint("tenant_id", "slug", name="uq_category_tenant_slug"),
    )
    op.create_index("ix_category_tenant_id", "category", ["tenant_id"])
    op.create_index("ix_category_parent_id", "category", ["parent_id"])
    op.create_index("ix_category_tenant_parent", "category", ["tenant_id", "parent_id"])

    op.create_table(
        "product",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        _tenant_column(),
        sa.Column("category_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("unit_of_measure_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=16), server_default="active", nullable=False),
        *_timestamps(),
        sa.CheckConstraint(
            "status IN ('active', 'archived')",
            name="ck_product_status",
        ),
        sa.ForeignKeyConstraint(
            ["category_id"],
            ["category.id"],
            name="fk_product_category_id_category",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"],
            ["tenant.id"],
            name="fk_product_tenant_id_tenant",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["unit_of_measure_id"],
            ["unit_of_measure.id"],
            name="fk_product_unit_of_measure_id_unit_of_measure",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_product"),
        sa.UniqueConstraint("tenant_id", "id", name="uq_product_tenant_id"),
    )
    op.create_index("ix_product_tenant_id", "product", ["tenant_id"])
    op.create_index("ix_product_category_id", "product", ["category_id"])
    op.create_index("ix_product_unit_of_measure_id", "product", ["unit_of_measure_id"])
    op.create_index("ix_product_tenant_status", "product", ["tenant_id", "status"])
    op.create_index("ix_product_tenant_category", "product", ["tenant_id", "category_id"])

    op.create_table(
        "product_variant",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        _tenant_column(),
        sa.Column("product_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("sku", postgresql.CITEXT(), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("barcode", postgresql.CITEXT(), nullable=True),
        sa.Column("price_minor", sa.BigInteger(), server_default="0", nullable=False),
        sa.Column("cost_minor", sa.BigInteger(), server_default="0", nullable=False),
        sa.Column("currency", sa.String(length=3), server_default="USD", nullable=False),
        sa.Column(
            "attributes",
            postgresql.JSONB(),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column("is_default", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("status", sa.String(length=16), server_default="active", nullable=False),
        *_timestamps(),
        sa.CheckConstraint("price_minor >= 0", name="ck_product_variant_price_nonnegative"),
        sa.CheckConstraint("cost_minor >= 0", name="ck_product_variant_cost_nonnegative"),
        sa.CheckConstraint(
            "currency ~ '^[A-Z]{3}$'",
            name="ck_product_variant_currency_format",
        ),
        sa.CheckConstraint(
            "status IN ('active', 'archived')",
            name="ck_product_variant_status",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "product_id"],
            ["product.tenant_id", "product.id"],
            name="fk_product_variant_tenant_product",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"],
            ["tenant.id"],
            name="fk_product_variant_tenant_id_tenant",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_product_variant"),
        sa.UniqueConstraint("tenant_id", "sku", name="uq_product_variant_tenant_sku"),
    )
    op.create_index("ix_product_variant_tenant_id", "product_variant", ["tenant_id"])
    op.create_index("ix_product_variant_product_id", "product_variant", ["product_id"])
    op.create_index(
        "ix_product_variant_tenant_product",
        "product_variant",
        ["tenant_id", "product_id"],
    )
    op.create_index(
        "uq_product_variant_barcode",
        "product_variant",
        ["tenant_id", "barcode"],
        unique=True,
        postgresql_where=sa.text("barcode IS NOT NULL"),
    )
    op.create_index(
        "uq_product_variant_default",
        "product_variant",
        ["product_id"],
        unique=True,
        postgresql_where=sa.text("is_default"),
    )

    op.create_table(
        "warehouse",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        _tenant_column(),
        sa.Column("code", postgresql.CITEXT(), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("address_line1", sa.String(length=200), nullable=True),
        sa.Column("address_line2", sa.String(length=200), nullable=True),
        sa.Column("city", sa.String(length=120), nullable=True),
        sa.Column("region", sa.String(length=120), nullable=True),
        sa.Column("postal_code", sa.String(length=32), nullable=True),
        sa.Column("country_code", sa.String(length=2), nullable=True),
        sa.Column("timezone", sa.String(length=64), server_default="UTC", nullable=False),
        sa.Column("status", sa.String(length=16), server_default="active", nullable=False),
        sa.Column("is_default", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        *_timestamps(),
        sa.CheckConstraint(
            "status IN ('active', 'inactive')",
            name="ck_warehouse_status",
        ),
        sa.CheckConstraint(
            "country_code IS NULL OR country_code ~ '^[A-Z]{2}$'",
            name="ck_warehouse_country_code_format",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"],
            ["tenant.id"],
            name="fk_warehouse_tenant_id_tenant",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_warehouse"),
        sa.UniqueConstraint("tenant_id", "id", name="uq_warehouse_tenant_id"),
        sa.UniqueConstraint("tenant_id", "code", name="uq_warehouse_tenant_code"),
    )
    op.create_index("ix_warehouse_tenant_id", "warehouse", ["tenant_id"])
    op.create_index("ix_warehouse_tenant_status", "warehouse", ["tenant_id", "status"])
    op.create_index(
        "uq_warehouse_default",
        "warehouse",
        ["tenant_id"],
        unique=True,
        postgresql_where=sa.text("is_default"),
    )

    op.create_table(
        "storage_location",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        _tenant_column(),
        sa.Column("warehouse_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("code", postgresql.CITEXT(), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("zone", sa.String(length=64), nullable=True),
        sa.Column("aisle", sa.String(length=64), nullable=True),
        sa.Column("rack", sa.String(length=64), nullable=True),
        sa.Column("bin", sa.String(length=64), nullable=True),
        sa.Column("status", sa.String(length=16), server_default="active", nullable=False),
        *_timestamps(),
        sa.CheckConstraint(
            "status IN ('active', 'inactive')",
            name="ck_storage_location_status",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "warehouse_id"],
            ["warehouse.tenant_id", "warehouse.id"],
            name="fk_storage_location_tenant_warehouse",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"],
            ["tenant.id"],
            name="fk_storage_location_tenant_id_tenant",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_storage_location"),
        sa.UniqueConstraint(
            "tenant_id",
            "warehouse_id",
            "code",
            name="uq_storage_location_tenant_warehouse_code",
        ),
    )
    op.create_index("ix_storage_location_tenant_id", "storage_location", ["tenant_id"])
    op.create_index("ix_storage_location_warehouse_id", "storage_location", ["warehouse_id"])
    op.create_index(
        "ix_storage_location_tenant_warehouse",
        "storage_location",
        ["tenant_id", "warehouse_id"],
    )

    op.create_table(
        "supplier",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        _tenant_column(),
        sa.Column("code", postgresql.CITEXT(), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("email", postgresql.CITEXT(), nullable=True),
        sa.Column("phone", sa.String(length=40), nullable=True),
        sa.Column("website", sa.String(length=255), nullable=True),
        sa.Column("address_line1", sa.String(length=200), nullable=True),
        sa.Column("address_line2", sa.String(length=200), nullable=True),
        sa.Column("city", sa.String(length=120), nullable=True),
        sa.Column("region", sa.String(length=120), nullable=True),
        sa.Column("postal_code", sa.String(length=32), nullable=True),
        sa.Column("country_code", sa.String(length=2), nullable=True),
        sa.Column("payment_terms", sa.String(length=120), nullable=True),
        sa.Column("lead_time_days", sa.Integer(), server_default="0", nullable=False),
        sa.Column("status", sa.String(length=16), server_default="active", nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        *_timestamps(),
        sa.CheckConstraint(
            "status IN ('active', 'inactive', 'archived')",
            name="ck_supplier_status",
        ),
        sa.CheckConstraint("lead_time_days >= 0", name="ck_supplier_lead_time_nonnegative"),
        sa.CheckConstraint(
            "country_code IS NULL OR country_code ~ '^[A-Z]{2}$'",
            name="ck_supplier_country_code_format",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"],
            ["tenant.id"],
            name="fk_supplier_tenant_id_tenant",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_supplier"),
        sa.UniqueConstraint("tenant_id", "id", name="uq_supplier_tenant_id"),
        sa.UniqueConstraint("tenant_id", "code", name="uq_supplier_tenant_code"),
    )
    op.create_index("ix_supplier_tenant_id", "supplier", ["tenant_id"])
    op.create_index("ix_supplier_tenant_status", "supplier", ["tenant_id", "status"])

    op.create_table(
        "supplier_contact",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        _tenant_column(),
        sa.Column("supplier_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("email", postgresql.CITEXT(), nullable=True),
        sa.Column("phone", sa.String(length=40), nullable=True),
        sa.Column("title", sa.String(length=120), nullable=True),
        sa.Column("is_primary", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        *_timestamps(),
        sa.ForeignKeyConstraint(
            ["tenant_id", "supplier_id"],
            ["supplier.tenant_id", "supplier.id"],
            name="fk_supplier_contact_tenant_supplier",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"],
            ["tenant.id"],
            name="fk_supplier_contact_tenant_id_tenant",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_supplier_contact"),
    )
    op.create_index("ix_supplier_contact_tenant_id", "supplier_contact", ["tenant_id"])
    op.create_index("ix_supplier_contact_supplier_id", "supplier_contact", ["supplier_id"])
    op.create_index(
        "ix_supplier_contact_tenant_supplier",
        "supplier_contact",
        ["tenant_id", "supplier_id"],
    )
    op.create_index(
        "uq_supplier_contact_primary",
        "supplier_contact",
        ["supplier_id"],
        unique=True,
        postgresql_where=sa.text("is_primary"),
    )

    for table in _TENANT_TABLES:
        op.execute(
            f"""
            ALTER TABLE {table} ENABLE ROW LEVEL SECURITY;
            ALTER TABLE {table} FORCE ROW LEVEL SECURITY;
            CREATE POLICY {table}_tenant_isolation ON {table}
              FOR ALL
              USING (tenant_id = {_CURRENT_TENANT})
              WITH CHECK (tenant_id = {_CURRENT_TENANT});
            """
        )

    op.execute(
        f"""
        DO $$
        BEGIN
          IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'stockflow_app') THEN
            GRANT USAGE ON SCHEMA public TO stockflow_app;
            GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE
              {", ".join(_TENANT_TABLES)}
              TO stockflow_app;
          END IF;
        END
        $$;
        """
    )


def downgrade() -> None:
    """Remove Phase 2 grants, policies, and tables."""
    op.execute(
        f"""
        DO $$
        BEGIN
          IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'stockflow_app') THEN
            REVOKE ALL ON TABLE
              {", ".join(_TENANT_TABLES)}
              FROM stockflow_app;
          END IF;
        END
        $$;
        """
    )
    for table in _TENANT_TABLES:
        op.execute(f"DROP POLICY IF EXISTS {table}_tenant_isolation ON {table};")
        op.execute(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY;")

    op.drop_table("supplier_contact")
    op.drop_table("supplier")
    op.drop_table("storage_location")
    op.drop_table("warehouse")
    op.drop_table("product_variant")
    op.drop_table("product")
    op.drop_table("category")
    op.drop_table("unit_of_measure")
