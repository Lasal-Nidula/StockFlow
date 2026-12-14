from alembic import op
import sqlalchemy as sa


revision = "20261216_0100"
down_revision = "20261215_0100_warehouse_capacity"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "inventory",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("tenant_id", sa.UUID(), nullable=False),
        sa.Column("product_id", sa.UUID(), nullable=False),
        sa.Column("warehouse_id", sa.UUID(), nullable=False),
        sa.Column("available_quantity", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("reserved_quantity", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("reorder_level", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("track_serial_numbers", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenant.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["product_id"], ["product.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["warehouse_id"], ["warehouse.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("tenant_id", "product_id", "warehouse_id", name="uq_inventory_tenant_product_warehouse"),
        sa.CheckConstraint("available_quantity >= 0", name="available_nonnegative"),
        sa.CheckConstraint("reserved_quantity >= 0", name="reserved_nonnegative"),
        sa.CheckConstraint("reorder_level >= 0", name="reorder_nonnegative"),
    )
    op.create_table(
        "inventory_movement",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("tenant_id", sa.UUID(), nullable=False),
        sa.Column("product_id", sa.UUID(), nullable=False),
        sa.Column("warehouse_id", sa.UUID(), nullable=False),
        sa.Column("movement_type", sa.String(), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("previous_balance", sa.Integer(), nullable=False),
        sa.Column("new_balance", sa.Integer(), nullable=False),
        sa.Column("reference_number", sa.String(length=64), nullable=True),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("user_id", sa.UUID(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenant.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["product_id"], ["product.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["warehouse_id"], ["warehouse.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["user_id"], ["app_user.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("uq_inventory_tenant_product_warehouse", "inventory", ["tenant_id", "product_id", "warehouse_id"], unique=True)
    op.create_index("ix_inventory_tenant_product", "inventory", ["tenant_id", "product_id"])
    op.create_index("ix_inventory_tenant_warehouse", "inventory", ["tenant_id", "warehouse_id"])
    op.create_index("ix_inventory_warehouse_available", "inventory", ["warehouse_id", "available_quantity"])
    op.create_index("ix_inventory_warehouse_reorder", "inventory", ["warehouse_id", "reorder_level"])
    op.create_index("ix_inventory_movement_tenant_product_warehouse", "inventory_movement", ["tenant_id", "product_id", "warehouse_id"])
    op.create_index("ix_inventory_movement_type", "inventory_movement", ["movement_type"])
    op.create_index("ix_inventory_movement_timestamp", "inventory_movement", ["created_at"])


def downgrade() -> None:
    op.drop_index("ix_inventory_movement_timestamp", "inventory_movement")
    op.drop_index("ix_inventory_movement_type", "inventory_movement")
    op.drop_index("ix_inventory_warehouse_reorder", "inventory")
    op.drop_index("ix_inventory_warehouse_available", "inventory")
    op.drop_index("ix_inventory_tenant_warehouse", "inventory")
    op.drop_index("ix_inventory_tenant_product", "inventory")
    op.drop_index("uq_inventory_tenant_product_warehouse", "inventory")
    op.drop_table("inventory_movement")
    op.drop_table("inventory")
