from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "20261214_0100"
down_revision = "20261213_0100"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Add brand and image_url to product
    op.add_column("product", sa.Column("brand", sa.String(length=100), nullable=True))
    op.add_column("product", sa.Column("image_url", sa.String(length=255), nullable=True))
    op.create_index(op.f("ix_product_brand"), "product", ["brand"])
    op.create_unique_constraint("uq_product_tenant_name", "product", ["tenant_id", "name"])


def downgrade() -> None:
    op.drop_constraint("uq_product_tenant_name", "product", type_="unique")
    op.drop_column("product", "image_url")
    op.drop_column("product", "brand")

