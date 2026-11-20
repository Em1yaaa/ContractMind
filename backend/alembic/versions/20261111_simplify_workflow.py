"""remove approval role, add business coordination and legal revision drafts

Revision ID: c2d3e4f5a6b7
Revises: a1b2c3d4e5f6
Create Date: 2026-11-11

The legal workflow ends at the reviewer's decision.  A revision goes back to the
requester (WAITING_BUSINESS), who either agrees, uploads the counterparty's new
version, or asks legal for another pass.  APPROVER accounts are converted to
REVIEWER; no contract, file, review record or feedback row is deleted.
"""

import sqlalchemy as sa

from alembic import op

revision = "c2d3e4f5a6b7"
down_revision = "a1b2c3d4e5f6"
branch_labels = None
depends_on = None

MYSQL_ARGS = {"mysql_charset": "utf8mb4", "mysql_collate": "utf8mb4_unicode_ci"}


def upgrade() -> None:
    op.add_column(
        "contracts",
        sa.Column(
            "ai_review_target", sa.String(length=30), nullable=False, server_default="PENDING_LEGAL"
        ),
    )
    op.add_column(
        "contract_versions",
        sa.Column("origin", sa.String(length=20), nullable=False, server_default="BUSINESS"),
    )

    op.create_table(
        "contract_business_responses",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("contract_id", sa.Integer(), sa.ForeignKey("contracts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("review_id", sa.Integer(), sa.ForeignKey("contract_reviews.id", ondelete="SET NULL")),
        sa.Column("contract_version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("responded_by_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("decision", sa.String(length=20), nullable=False),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime()),
        sa.Column("updated_at", sa.DateTime()),
        **MYSQL_ARGS,
    )
    op.create_index(
        "ix_contract_business_responses_contract_id", "contract_business_responses", ["contract_id"]
    )
    op.create_index(
        "ix_contract_business_responses_responded_by_id",
        "contract_business_responses",
        ["responded_by_id"],
    )
    op.create_index("ix_contract_business_responses_decision", "contract_business_responses", ["decision"])

    # ---- data migration (non destructive) ---------------------------------
    op.execute("UPDATE users SET role = 'REVIEWER' WHERE role = 'APPROVER'")
    op.execute(
        """
        UPDATE contracts SET workflow_status = CASE workflow_status
            WHEN 'PENDING_APPROVAL' THEN 'PASSED'
            WHEN 'APPROVED' THEN 'PASSED'
            WHEN 'REVISION_REQUIRED' THEN 'WAITING_BUSINESS'
            WHEN 'ON_HOLD' THEN 'PENDING_LEGAL'
            ELSE workflow_status END
        """
    )
    op.execute("UPDATE contracts SET ai_review_target = 'PENDING_LEGAL' WHERE ai_review_target IS NULL")
    op.execute(
        "UPDATE contract_versions SET origin = 'MIGRATION' WHERE change_note = '迁移前既有版本'"
    )

    # ---- remove the approval role artifacts --------------------------------
    op.drop_table("contract_approvals")
    op.drop_constraint("fk_contracts_approved_by_id_users", "contracts", type_="foreignkey")
    op.drop_column("contracts", "approved_at")
    op.drop_column("contracts", "approved_by_id")


def downgrade() -> None:
    op.add_column("contracts", sa.Column("approved_by_id", sa.Integer(), nullable=True))
    op.add_column("contracts", sa.Column("approved_at", sa.DateTime(), nullable=True))
    op.create_foreign_key(
        "fk_contracts_approved_by_id_users",
        "contracts",
        "users",
        ["approved_by_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_table(
        "contract_approvals",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("contract_id", sa.Integer(), sa.ForeignKey("contracts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("contract_version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("review_id", sa.Integer(), sa.ForeignKey("contract_reviews.id", ondelete="SET NULL")),
        sa.Column("approver_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("decision", sa.String(length=20), nullable=False),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column("decided_at", sa.DateTime()),
        sa.Column("created_at", sa.DateTime()),
        sa.Column("updated_at", sa.DateTime()),
        **MYSQL_ARGS,
    )
    op.execute(
        """
        UPDATE contracts SET workflow_status = CASE workflow_status
            WHEN 'PASSED' THEN 'PENDING_APPROVAL'
            WHEN 'WAITING_BUSINESS' THEN 'REVISION_REQUIRED'
            ELSE workflow_status END
        """
    )
    op.drop_table("contract_business_responses")
    op.drop_column("contract_versions", "origin")
    op.drop_column("contracts", "ai_review_target")
