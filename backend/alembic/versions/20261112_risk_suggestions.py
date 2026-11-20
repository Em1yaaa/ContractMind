"""risk treatment suggestion library and per-risk suggestion records

Revision ID: d4e5f6a7b8c9
Revises: c2d3e4f5a6b7
Create Date: 2026-11-12

Additive migration: adds the enterprise suggestion library, the per-risk
suggestion instances and the contract's own party role.  Existing contracts,
risk rules, standard clauses, review records and files are untouched.
"""

import sqlalchemy as sa

from alembic import op

revision = "d4e5f6a7b8c9"
down_revision = "c2d3e4f5a6b7"
branch_labels = None
depends_on = None

MYSQL_ARGS = {"mysql_charset": "utf8mb4", "mysql_collate": "utf8mb4_unicode_ci"}


def upgrade() -> None:
    op.add_column(
        "contracts",
        sa.Column("our_party_role", sa.String(length=20), nullable=False, server_default="ANY"),
    )

    op.create_table(
        "risk_suggestions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("risk_type", sa.String(length=80), nullable=False),
        sa.Column("applicable_contract_types", sa.JSON(), nullable=True),
        sa.Column("party_role", sa.String(length=20), nullable=False, server_default="ANY"),
        sa.Column("condition_text", sa.Text(), nullable=True),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("recommended_action", sa.String(length=60), nullable=False, server_default="REPLACE"),
        sa.Column("template_text", sa.Text(), nullable=False),
        sa.Column("alternatives", sa.JSON(), nullable=True),
        sa.Column("is_mandatory", sa.Boolean(), nullable=False, server_default=sa.text("0")),
        sa.Column(
            "standard_clause_id",
            sa.Integer(),
            sa.ForeignKey("standard_clauses.id", ondelete="SET NULL"),
        ),
        sa.Column("priority", sa.Integer(), nullable=False, server_default="50"),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.text("1")),
        sa.Column("created_at", sa.DateTime()),
        sa.Column("updated_at", sa.DateTime()),
        **MYSQL_ARGS,
    )
    op.create_index("ix_risk_suggestions_risk_type", "risk_suggestions", ["risk_type"])

    op.create_table(
        "contract_risk_suggestions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("contract_id", sa.Integer(), sa.ForeignKey("contracts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("review_version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("risk_finding_id", sa.Integer(), sa.ForeignKey("risk_findings.id", ondelete="SET NULL")),
        sa.Column("risk_type", sa.String(length=80), nullable=False),
        sa.Column("risk_name", sa.String(length=120), nullable=True),
        sa.Column("risk_level", sa.String(length=10), nullable=True),
        sa.Column("clause_number", sa.String(length=50), nullable=True),
        sa.Column("library_id", sa.Integer(), sa.ForeignKey("risk_suggestions.id", ondelete="SET NULL")),
        sa.Column("matched_library_ids", sa.JSON(), nullable=True),
        sa.Column("enterprise_text", sa.Text(), nullable=True),
        sa.Column("standard_clause_id", sa.Integer(), sa.ForeignKey("standard_clauses.id", ondelete="SET NULL")),
        sa.Column("standard_text", sa.Text(), nullable=True),
        sa.Column("ai_text", sa.Text(), nullable=True),
        sa.Column("final_text", sa.Text(), nullable=True),
        sa.Column("alternatives", sa.JSON(), nullable=True),
        sa.Column("source", sa.String(length=20), nullable=False, server_default="AI_ONLY"),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="PROPOSED"),
        sa.Column("reviewer_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("reviewer_note", sa.Text(), nullable=True),
        sa.Column("reject_reason", sa.Text(), nullable=True),
        sa.Column("published_at", sa.DateTime()),
        sa.Column("generated_by", sa.String(length=30), nullable=True),
        sa.Column("created_at", sa.DateTime()),
        sa.Column("updated_at", sa.DateTime()),
        **MYSQL_ARGS,
    )
    op.create_index(
        "ix_contract_risk_suggestions_contract_id", "contract_risk_suggestions", ["contract_id"]
    )
    op.create_index(
        "ix_contract_risk_suggestions_risk_finding_id",
        "contract_risk_suggestions",
        ["risk_finding_id"],
    )
    op.create_index("ix_contract_risk_suggestions_risk_type", "contract_risk_suggestions", ["risk_type"])
    op.create_index("ix_contract_risk_suggestions_status", "contract_risk_suggestions", ["status"])
    op.create_index("ix_contract_risk_suggestions_reviewer_id", "contract_risk_suggestions", ["reviewer_id"])
    op.create_index(
        "ix_contract_risk_suggestions_version",
        "contract_risk_suggestions",
        ["contract_id", "review_version"],
    )


def downgrade() -> None:
    op.drop_table("contract_risk_suggestions")
    op.drop_table("risk_suggestions")
    op.drop_column("contracts", "our_party_role")
