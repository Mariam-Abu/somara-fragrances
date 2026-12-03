"""Add an append-only inventory adjustment history.

Revision ID: 0004_stock_movement_history
Revises: 0003_paystack_payment_details
"""
from alembic import op
import sqlalchemy as sa

revision = "0004_stock_movement_history"
down_revision = "0003_paystack_payment_details"
branch_labels = None
depends_on = None


def upgrade():
    if not sa.inspect(op.get_bind()).has_table("stock_movements"):
        op.create_table(
            "stock_movements",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column(
                "product_id",
                sa.Integer(),
                sa.ForeignKey("products.id", ondelete="RESTRICT"),
                nullable=False,
            ),
            sa.Column("size_ml", sa.Integer(), nullable=False),
            sa.Column("previous_quantity", sa.Integer(), nullable=False),
            sa.Column("new_quantity", sa.Integer(), nullable=False),
            sa.Column("change_quantity", sa.Integer(), nullable=False),
            sa.Column("reason", sa.String(length=255), nullable=False),
            sa.Column(
                "changed_by_user_id",
                sa.Integer(),
                sa.ForeignKey("users.id", ondelete="SET NULL"),
                nullable=True,
            ),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.func.now(),
            ),
        )
        op.create_index(
            "ix_stock_movements_product_id", "stock_movements", ["product_id"]
        )
        op.create_index(
            "ix_stock_movements_changed_by_user_id",
            "stock_movements",
            ["changed_by_user_id"],
        )
        op.create_index(
            "ix_stock_movements_created_at", "stock_movements", ["created_at"]
        )


def downgrade():
    raise RuntimeError(
        "This migration is intentionally forward-only to preserve inventory audit history."
    )
