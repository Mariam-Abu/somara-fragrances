"""Add independent 10 ml pricing and inventory.

Revision ID: 0002_fragrance_sizes
Revises: 0001_safe_checkout_extensions
"""
from alembic import op
import sqlalchemy as sa

revision = "0002_fragrance_sizes"
down_revision = "0001_safe_checkout_extensions"
branch_labels = None
depends_on = None


def _columns(table_name: str) -> set[str]:
    inspector = sa.inspect(op.get_bind())
    return {column["name"] for column in inspector.get_columns(table_name)}


def upgrade():
    additions = {
        "products": [
            sa.Column("price_10ml_ngn", sa.Numeric(12, 2), nullable=True),
            sa.Column("stock_10ml_quantity", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("reserved_10ml_quantity", sa.Integer(), nullable=False, server_default="0"),
        ],
        "order_items": [
            sa.Column("size_ml", sa.Integer(), nullable=True),
        ],
    }
    for table_name, columns in additions.items():
        existing = _columns(table_name)
        for column in columns:
            if column.name not in existing:
                op.add_column(table_name, column)

    op.execute(
        "UPDATE order_items SET size_ml = "
        "(SELECT products.size_ml FROM products WHERE products.id = order_items.product_id) "
        "WHERE size_ml IS NULL"
    )


def downgrade():
    raise RuntimeError(
        "This migration is intentionally forward-only to protect existing commerce data."
    )
