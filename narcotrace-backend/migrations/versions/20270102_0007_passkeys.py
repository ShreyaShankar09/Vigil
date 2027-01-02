"""add WebAuthn passkeys and one-time challenges

Revision ID: 20270102_0007
Revises: 20261118_0006
"""

from alembic import op
import sqlalchemy as sa


revision = "20270102_0007"
down_revision = "20261118_0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "passkey_credentials",
        sa.Column("credential_id", sa.String(length=1024), nullable=False),
        sa.Column("officer_id", sa.String(length=20), nullable=False),
        sa.Column("public_key", sa.LargeBinary(), nullable=False),
        sa.Column("sign_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("transports", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["officer_id"], ["officers.officer_id"]),
        sa.PrimaryKeyConstraint("credential_id"),
    )
    op.create_index(
        "ix_passkey_credentials_officer_id",
        "passkey_credentials",
        ["officer_id"],
        unique=False,
    )
    op.create_table(
        "webauthn_challenges",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("officer_id", sa.String(length=20), nullable=False),
        sa.Column("purpose", sa.String(length=24), nullable=False),
        sa.Column("challenge", sa.String(length=256), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["officer_id"], ["officers.officer_id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_webauthn_challenges_expiry",
        "webauthn_challenges",
        ["expires_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_webauthn_challenges_expiry", table_name="webauthn_challenges")
    op.drop_table("webauthn_challenges")
    op.drop_index("ix_passkey_credentials_officer_id", table_name="passkey_credentials")
    op.drop_table("passkey_credentials")
