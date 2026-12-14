from alembic import op
import sqlalchemy as sa


revision = "20261215_0100"
down_revision = "20261214_0100_product_brand_image_unique"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("warehouse", sa.Column("capacity", sa.Integer(), nullable=True))
    op.add_column("warehouse", sa.Column("capacity_unit", sa.String(length=16), nullable=True))


def downgrade() -> None:
    op.drop_column("warehouse", "capacity")
    op.drop_column("warehouse", "capacity_unit")
