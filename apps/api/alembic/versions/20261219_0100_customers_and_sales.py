from alembic import op
import sqlalchemy as sa


revision = "20261217_0100"
down_revision = "20261217_0100_purchase_orders"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "purchase_order",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("tenant_id", sa.UUID(), nullable=False),
        sa.Column("supplier_id", sa.UUID(), nullable=False),
        sa.Column("warehouse_id", sa.UUID(), nullable=False),
        sa.Column("purchase_order_number", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(), nullable=False, server_default="draft"),
        sa.Column("purchase_date", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("include_taxes", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("include_discounts", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["supplier_id"], ["supplier.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenant.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["warehouse_id"], ["warehouse.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_po_tenant_status", "purchase_order", ["tenant_id", "status"])
    op.create_index("ix_po_tenant_supplier", "purchase_order", ["tenant_id", "supplier_id"])
    op.create_index("ix_po_tenant_warehouse", "purchase_order", ["tenant_id", "warehouse_id"])
    op.create_unique_constraint("uq_po_tenant_number", "purchase_order", ["tenant_id", "purchase_order_number"])

    op.create_table(
        "purchase_order_item",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("tenant_id", sa.UUID(), nullable=False),
        sa.Column("purchase_order_id", sa.UUID(), nullable=False),
        sa.Column("product_id", sa.UUID(), nullable=True),
        sa.Column("quantity", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.Column("unit_purchase_price", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("supplier_product_code", sa.String(length=64), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("tenant_id", sa.UUID(), nullable=False),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenant.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["purchase_order_id"], ["purchase_order.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("poi_po_tenant", "purchase_order_item", ["tenant_id", "purchase_order_id"])
    op.create_index("poi_po_product", "purchase_order_item", ["tenant_id", "product_id"])

    op.create_table(
        "purchase_order_history",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("purchase_order_id", sa.UUID(), nullable=False),
        sa.Column("previous_status", sa.String(), nullable=False),
        sa.Column("new_status", sa.String(), nullable=False),
        sa.Column("changed_by", sa.UUID(), nullable=True),
        sa.Column("changed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(["purchase_order_id"], ["purchase_order.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["changed_by"], ["app_user.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("poh_po_tenant", "purchase_order_history", ["tenant_id", "purchase_order_id"])
    op.create_index("poh_po_status_timestamp", "purchase_order_history", ["purchase_order_id", "changed_at"])


def downgrade() -> None:
    op.drop_index("poh_po_status_timestamp", "purchase_order_history")
    op.drop_index("poh_po_tenant", "purchase_order_history")
    op.drop_table("purchase_order_history")
    op.drop_index("poi_po_product", "purchase_order_item")
    op.drop_index("poi_po_tenant", "purchase_order_item")
    op.drop_table("purchase_order_item")
    op.drop_index("ix_po_tenant_status", "purchase_order")
    op.drop_index("ix_po_tenant_supplier", "purchase_order")
    op.drop_index("ix_po_tenant_warehouse", "purchase_order")
    op.drop_constraint("uq_po_tenant_number", "purchase_order", type_="unique")
    op.drop_table("purchase_order")
