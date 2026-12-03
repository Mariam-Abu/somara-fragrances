"""Persist Paystack transaction details and webhook idempotency keys.

Revision ID: 0003_paystack_payment_details
Revises: 0002_fragrance_sizes
"""
from alembic import op
import sqlalchemy as sa

revision = "0003_paystack_payment_details"
down_revision = "0002_fragrance_sizes"
branch_labels = None
depends_on = None


def _columns(table_name: str) -> set[str]:
    inspector = sa.inspect(op.get_bind())
    return {column["name"] for column in inspector.get_columns(table_name)}


def upgrade():
    existing_columns = _columns("orders")
    if "payment_transaction_id" not in existing_columns:
        op.add_column(
            "orders",
            sa.Column("payment_transaction_id", sa.String(length=100), nullable=True),
        )
    if "payment_method" not in existing_columns:
        op.add_column(
            "orders",
            sa.Column("payment_method", sa.String(length=60), nullable=True),
        )
    if "payment_environment" not in existing_columns:
        op.add_column(
            "orders",
            sa.Column("payment_environment", sa.String(length=10), nullable=True),
        )

    inspector = sa.inspect(op.get_bind())
    indexes = {index["name"] for index in inspector.get_indexes("orders")}
    unique_constraints = inspector.get_unique_constraints("orders")
    transaction_id_is_unique = any(
        constraint.get("column_names") == ["payment_transaction_id"]
        for constraint in unique_constraints
    ) or "uq_orders_payment_transaction_id" in indexes
    if not transaction_id_is_unique:
        op.create_index(
            "uq_orders_payment_transaction_id",
            "orders",
            ["payment_transaction_id"],
            unique=True,
        )

    if not sa.inspect(op.get_bind()).has_table("payment_webhook_events"):
        op.create_table(
            "payment_webhook_events",
            sa.Column("event_key", sa.String(length=64), primary_key=True),
            sa.Column("event_type", sa.String(length=80), nullable=False),
            sa.Column("payment_reference", sa.String(length=100), nullable=False),
            sa.Column("received_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index(
            "ix_payment_webhook_events_payment_reference",
            "payment_webhook_events",
            ["payment_reference"],
        )


def downgrade():
    raise RuntimeError(
        "This migration is intentionally forward-only to protect existing commerce data."
    )
