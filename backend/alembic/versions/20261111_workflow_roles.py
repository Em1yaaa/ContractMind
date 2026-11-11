"""enterprise roles, workflow, review rounds, versions, approvals, audit

Revision ID: a1b2c3d4e5f6
Revises: 1d0dda5fda08
Create Date: 2026-11-11

Additive migration: existing contracts, users, review tasks, risk findings and
feedback are preserved. Legacy contracts are backfilled as business version V1
with a workflow state derived from their current AI status.
"""

import sqlalchemy as sa

from alembic import op

revision = "a1b2c3d4e5f6"
down_revision = "1d0dda5fda08"
branch_labels = None
depends_on = None

MYSQL_ARGS = {"mysql_charset": "utf8mb4", "mysql_collate": "utf8mb4_unicode_ci"}


def upgrade() -> None:
    op.add_column("contracts", sa.Column("version", sa.Integer(), nullable=False, server_default="1"))
    op.add_column(
        "contracts",
        sa.Column(
            "workflow_status", sa.String(length=30), nullable=False, server_default="AI_PROCESSING"
        ),
    )
    op.add_column(
        "contracts", sa.Column("partner_name", sa.String(length=255), nullable=False, server_default="")
    )
    op.add_column(
        "contracts", sa.Column("amount", sa.String(length=80), nullable=False, server_default="")
    )
    op.add_column("contracts", sa.Column("business_context", sa.Text(), nullable=True))
    op.add_column("contracts", sa.Column("claimed_by_id", sa.Integer(), nullable=True))
    op.add_column("contracts", sa.Column("claimed_at", sa.DateTime(), nullable=True))
    op.add_column("contracts", sa.Column("last_conclusion", sa.String(length=20), nullable=True))
    op.add_column("contracts", sa.Column("approved_by_id", sa.Integer(), nullable=True))
    op.add_column("contracts", sa.Column("approved_at", sa.DateTime(), nullable=True))
    op.create_index("ix_contracts_version", "contracts", ["version"])
    op.create_index("ix_contracts_workflow_status", "contracts", ["workflow_status"])
    op.create_index("ix_contracts_claimed_by_id", "contracts", ["claimed_by_id"])
    op.create_foreign_key(
        "fk_contracts_claimed_by_id_users",
        "contracts",
        "users",
        ["claimed_by_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_foreign_key(
        "fk_contracts_approved_by_id_users",
        "contracts",
        "users",
        ["approved_by_id"],
        ["id"],
        ondelete="SET NULL",
    )

    op.create_table(
        "contract_versions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("contract_id", sa.Integer(), sa.ForeignKey("contracts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("version_no", sa.Integer(), nullable=False),
        sa.Column("stored_filename", sa.String(length=100), nullable=False),
        sa.Column("original_filename", sa.String(length=255), nullable=False),
        sa.Column("file_type", sa.String(length=12), nullable=False),
        sa.Column("file_size", sa.Integer(), nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column("uploaded_by_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("change_note", sa.Text(), nullable=True),
        sa.Column("is_current", sa.Boolean(), nullable=False, server_default=sa.text("1")),
        sa.Column("created_at", sa.DateTime()),
        sa.Column("updated_at", sa.DateTime()),
        sa.UniqueConstraint("contract_id", "version_no", name="uq_contract_versions_no"),
        **MYSQL_ARGS,
    )
    op.create_index("ix_contract_versions_contract_id", "contract_versions", ["contract_id"])
    op.create_index("ix_contract_versions_uploaded_by_id", "contract_versions", ["uploaded_by_id"])

    op.create_table(
        "contract_attachments",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("contract_id", sa.Integer(), sa.ForeignKey("contracts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("version_no", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("uploaded_by_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("original_filename", sa.String(length=255), nullable=False),
        sa.Column("stored_filename", sa.String(length=100), nullable=False),
        sa.Column("file_type", sa.String(length=12), nullable=False),
        sa.Column("file_size", sa.Integer(), nullable=False),
        sa.Column("note", sa.String(length=255), nullable=True),
        sa.Column("created_at", sa.DateTime()),
        sa.Column("updated_at", sa.DateTime()),
        **MYSQL_ARGS,
    )
    op.create_index("ix_contract_attachments_contract_id", "contract_attachments", ["contract_id"])

    op.create_table(
        "contract_reviews",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("contract_id", sa.Integer(), sa.ForeignKey("contracts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("contract_version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("review_round", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("reviewer_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("ai_review_version", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="CLAIMED"),
        sa.Column("conclusion", sa.String(length=20), nullable=True),
        sa.Column("opinion", sa.Text(), nullable=True),
        sa.Column("internal_note", sa.Text(), nullable=True),
        sa.Column("claimed_at", sa.DateTime(), nullable=True),
        sa.Column("submitted_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime()),
        sa.Column("updated_at", sa.DateTime()),
        sa.UniqueConstraint("contract_id", "review_round", name="uq_contract_reviews_round"),
        **MYSQL_ARGS,
    )
    op.create_index("ix_contract_reviews_contract_id", "contract_reviews", ["contract_id"])
    op.create_index("ix_contract_reviews_reviewer_id", "contract_reviews", ["reviewer_id"])
    op.create_index("ix_contract_reviews_status", "contract_reviews", ["status"])
    op.create_index(
        "ix_contract_reviews_version", "contract_reviews", ["contract_id", "contract_version"]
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
    op.create_index("ix_contract_approvals_contract_id", "contract_approvals", ["contract_id"])
    op.create_index("ix_contract_approvals_approver_id", "contract_approvals", ["approver_id"])
    op.create_index("ix_contract_approvals_decision", "contract_approvals", ["decision"])

    op.create_table(
        "audit_logs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("actor_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("actor_name", sa.String(length=80), nullable=False, server_default=""),
        sa.Column("actor_role", sa.String(length=20), nullable=False, server_default=""),
        sa.Column("action", sa.String(length=60), nullable=False),
        sa.Column("target_type", sa.String(length=40), nullable=False, server_default=""),
        sa.Column("target_id", sa.Integer(), nullable=True),
        sa.Column("detail", sa.JSON(), nullable=True),
        sa.Column("ip", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime()),
        sa.Column("updated_at", sa.DateTime()),
        **MYSQL_ARGS,
    )
    op.create_index("ix_audit_logs_actor_id", "audit_logs", ["actor_id"])
    op.create_index("ix_audit_logs_action", "audit_logs", ["action"])
    op.create_index("ix_audit_logs_target_id", "audit_logs", ["target_id"])

    # ---- data backfill (non destructive) ---------------------------------
    op.execute(
        """
        UPDATE contracts SET workflow_status = CASE
            WHEN status = 'COMPLETED' THEN 'PENDING_LEGAL'
            WHEN status = 'FAILED' THEN 'FAILED'
            ELSE 'AI_PROCESSING' END
        """
    )
    op.execute("UPDATE contracts SET version = 1 WHERE version IS NULL")
    op.execute(
        """
        INSERT INTO contract_versions
            (contract_id, version_no, stored_filename, original_filename, file_type, file_size,
             sha256, uploaded_by_id, change_note, is_current, created_at, updated_at)
        SELECT c.id, 1, c.stored_filename, c.original_filename, c.file_type, c.file_size,
               c.sha256, c.owner_id, '迁移前既有版本', 1,
               COALESCE(c.created_at, CURRENT_TIMESTAMP), COALESCE(c.created_at, CURRENT_TIMESTAMP)
        FROM contracts c
        WHERE NOT EXISTS (
            SELECT 1 FROM contract_versions v WHERE v.contract_id = c.id AND v.version_no = 1
        )
        """
    )


def downgrade() -> None:
    op.drop_table("audit_logs")
    op.drop_table("contract_approvals")
    op.drop_table("contract_reviews")
    op.drop_table("contract_attachments")
    op.drop_table("contract_versions")
    op.drop_constraint("fk_contracts_approved_by_id_users", "contracts", type_="foreignkey")
    op.drop_constraint("fk_contracts_claimed_by_id_users", "contracts", type_="foreignkey")
    op.drop_index("ix_contracts_claimed_by_id", table_name="contracts")
    op.drop_index("ix_contracts_workflow_status", table_name="contracts")
    op.drop_index("ix_contracts_version", table_name="contracts")
    for column in (
        "approved_at",
        "approved_by_id",
        "last_conclusion",
        "claimed_at",
        "claimed_by_id",
        "business_context",
        "amount",
        "partner_name",
        "workflow_status",
        "version",
    ):
        op.drop_column("contracts", column)
