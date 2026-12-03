"""Add reserved stock, delivery zones, payment state, and signup records.

Revision ID: 0001_safe_checkout_extensions
Revises:
"""
from alembic import op
import sqlalchemy as sa

from app import models

revision = "0001_safe_checkout_extensions"
down_revision = None
branch_labels = None
depends_on = None


def _columns(table_name: str) -> set[str]:
    inspector = sa.inspect(op.get_bind())
    return {column["name"] for column in inspector.get_columns(table_name)}


def upgrade():
    bind = op.get_bind()
    models.Base.metadata.create_all(bind=bind)

    additions = {
        "products": [
            sa.Column("category", sa.String(length=80), nullable=True),
            sa.Column("reserved_quantity", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("fragrance_family", sa.String(length=80), nullable=True),
            sa.Column("intensity", sa.String(length=40), nullable=True),
            sa.Column("occasions", sa.String(length=255), nullable=True),
        ],
        "orders": [
            sa.Column("delivery_city", sa.String(length=100), nullable=True),
            sa.Column("delivery_zone_id", sa.Integer(), nullable=True),
            sa.Column("payment_reference", sa.String(length=100), nullable=True),
            sa.Column("paid_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("reservation_expires_at", sa.DateTime(timezone=True), nullable=True),
        ],
    }
    for table_name, columns in additions.items():
        existing = _columns(table_name)
        for column in columns:
            if column.name not in existing:
                op.add_column(table_name, column)

    inspector = sa.inspect(op.get_bind())
    foreign_keys = inspector.get_foreign_keys("orders")
    if not any(
        fk.get("constrained_columns") == ["delivery_zone_id"]
        and fk.get("referred_table") == "delivery_zones"
        for fk in foreign_keys
    ):
        op.create_foreign_key(
            "fk_orders_delivery_zone_id_delivery_zones",
            "orders",
            "delivery_zones",
            ["delivery_zone_id"],
            ["id"],
        )

    unique_constraints = inspector.get_unique_constraints("orders")
    unique_indexes = inspector.get_indexes("orders")
    has_payment_ref_unique = any(
        constraint.get("column_names") == ["payment_reference"]
        for constraint in unique_constraints
    ) or any(
        index.get("column_names") == ["payment_reference"] and index.get("unique")
        for index in unique_indexes
    )
    if not has_payment_ref_unique:
        op.create_index(
            "uq_orders_payment_reference",
            "orders",
            ["payment_reference"],
            unique=True,
        )
    index_names = {index.get("name") for index in sa.inspect(op.get_bind()).get_indexes("delivery_zones")}
    if "uq_delivery_zone_location" not in index_names:
        op.create_index(
            "uq_delivery_zone_location",
            "delivery_zones",
            [
                sa.text("lower(state)"),
                sa.text("lower(coalesce(city, ''))"),
            ],
            unique=True,
        )


def downgrade():
    raise RuntimeError(
        "This migration is intentionally forward-only to protect existing commerce data."
    )
