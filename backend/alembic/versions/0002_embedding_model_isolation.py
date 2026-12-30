"""Embedding model-version isolation and unconstrained pgvector dimensions.

Revision ID: 0002_embedding_model_isolation
Revises: 0001_initial
Create Date: 2026-12-30
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002_embedding_model_isolation"
down_revision: str | None = "0001_initial"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    theme_cols = {c["name"] for c in inspector.get_columns("themes")}
    if "embedding_model" not in theme_cols:
        op.add_column("themes", sa.Column("embedding_model", sa.String(length=100), nullable=True))

    uq_names = {c["name"] for c in inspector.get_unique_constraints("feedback_embeddings") if c.get("name")}
    idx_names = {i["name"] for i in inspector.get_indexes("feedback_embeddings") if i.get("name")}

    if bind.dialect.name == "postgresql":
        op.execute("ALTER TABLE feedback_embeddings ALTER COLUMN vector TYPE vector")
        op.execute("ALTER TABLE themes ALTER COLUMN centroid_vector TYPE vector")
        if "uq_embedding_feedback" in uq_names:
            op.drop_constraint("uq_embedding_feedback", "feedback_embeddings", type_="unique")
        if "uq_embedding_feedback_model" not in uq_names:
            op.create_unique_constraint(
                "uq_embedding_feedback_model", "feedback_embeddings", ["feedback_id", "model_name"]
            )
        if "ix_embedding_workspace_model" not in idx_names:
            op.create_index(
                "ix_embedding_workspace_model",
                "feedback_embeddings",
                ["workspace_id", "model_name"],
            )
    else:
        if "uq_embedding_feedback" in uq_names or "uq_embedding_feedback_model" not in uq_names:
            with op.batch_alter_table("feedback_embeddings") as batch_op:
                if "uq_embedding_feedback" in uq_names:
                    batch_op.drop_constraint("uq_embedding_feedback", type_="unique")
                if "uq_embedding_feedback_model" not in uq_names:
                    batch_op.create_unique_constraint(
                        "uq_embedding_feedback_model", ["feedback_id", "model_name"]
                    )
        if "ix_embedding_workspace_model" not in idx_names:
            op.create_index(
                "ix_embedding_workspace_model",
                "feedback_embeddings",
                ["workspace_id", "model_name"],
            )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    uq_names = {c["name"] for c in inspector.get_unique_constraints("feedback_embeddings") if c.get("name")}
    idx_names = {i["name"] for i in inspector.get_indexes("feedback_embeddings") if i.get("name")}
    theme_cols = {c["name"] for c in inspector.get_columns("themes")}

    if bind.dialect.name == "postgresql":
        if "uq_embedding_feedback_model" in uq_names:
            op.drop_constraint("uq_embedding_feedback_model", "feedback_embeddings", type_="unique")
        if "ix_embedding_workspace_model" in idx_names:
            op.drop_index("ix_embedding_workspace_model", table_name="feedback_embeddings")
    else:
        if "ix_embedding_workspace_model" in idx_names:
            op.drop_index("ix_embedding_workspace_model", table_name="feedback_embeddings")
        if "uq_embedding_feedback_model" in uq_names:
            with op.batch_alter_table("feedback_embeddings") as batch_op:
                batch_op.drop_constraint("uq_embedding_feedback_model", type_="unique")
    if "embedding_model" in theme_cols:
        op.drop_column("themes", "embedding_model")
