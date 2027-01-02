"""remove suspected substance and make case ids unique

Revision ID: 20261118_0006
Revises: 20261118_0005
"""

from alembic import op
import sqlalchemy as sa
import hashlib


revision = "20261118_0006"
down_revision = "20261118_0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    rows = bind.execute(
        sa.text(
            "SELECT id, case_id, captured_at FROM evidence "
            "ORDER BY case_id, captured_at, id"
        )
    ).mappings().all()
    used: set[str] = set()
    for row in rows:
        case_id = str(row["case_id"])
        if case_id not in used:
            used.add(case_id)
            continue
        evidence_id = str(row["id"])
        captured_at = row["captured_at"]
        date = captured_at.strftime("%Y%m%d") if hasattr(captured_at, "strftime") else str(captured_at)[:10].replace("-", "")
        attempt = 0
        while True:
            suffix = hashlib.sha256(
                f"{evidence_id}:{attempt}".encode("utf-8")
            ).hexdigest()[:4].upper()
            replacement = f"NT-{date}-{suffix}"
            if replacement not in used:
                break
            attempt += 1
        bind.execute(
            sa.text("UPDATE evidence SET case_id = :case_id WHERE id = :evidence_id"),
            {"case_id": replacement, "evidence_id": evidence_id},
        )
        used.add(replacement)
    if bind.dialect.name == "sqlite":
        with op.batch_alter_table("evidence") as batch_op:
            batch_op.drop_column("substance")
            batch_op.create_unique_constraint("uq_evidence_case_id", ["case_id"])
    else:
        op.drop_column("evidence", "substance")
        op.create_unique_constraint("uq_evidence_case_id", "evidence", ["case_id"])


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "sqlite":
        with op.batch_alter_table("evidence") as batch_op:
            batch_op.drop_constraint("uq_evidence_case_id", type_="unique")
            batch_op.add_column(
                sa.Column("substance", sa.String(length=80), nullable=True)
            )
    else:
        op.drop_constraint("uq_evidence_case_id", "evidence", type_="unique")
        op.add_column(
            "evidence",
            sa.Column("substance", sa.String(length=80), nullable=True),
        )
