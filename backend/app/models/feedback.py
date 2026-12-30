from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, EmbeddingVector
from app.core.security import utcnow
from app.models.base import TimestampMixin, new_id

if TYPE_CHECKING:
    from app.models.product import Insight


class Feedback(Base, TimestampMixin):
    __tablename__ = "feedback"
    __table_args__ = (
        UniqueConstraint("workspace_id", "content_hash", name="uq_feedback_workspace_hash"),
        Index("ix_feedback_workspace_created", "workspace_id", "feedback_date"),
        Index("ix_feedback_workspace_area", "workspace_id", "product_area"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    workspace_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True
    )
    external_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    customer_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    customer_segment: Mapped[str | None] = mapped_column(String(100), nullable=True)
    feedback_text: Mapped[str] = mapped_column(Text, nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    source: Mapped[str] = mapped_column(String(64), default="Manual entry", nullable=False)
    product_area: Mapped[str] = mapped_column(String(100), default="General", nullable=False)
    feedback_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    import_batch_id: Mapped[str | None] = mapped_column(String(36), nullable=True)

    classification: Mapped["Classification | None"] = relationship(
        back_populates="feedback", uselist=False, cascade="all, delete-orphan"
    )
    embeddings: Mapped[list["FeedbackEmbedding"]] = relationship(
        back_populates="feedback", cascade="all, delete-orphan"
    )
    theme_links: Mapped[list["ThemeFeedback"]] = relationship(
        back_populates="feedback", cascade="all, delete-orphan"
    )


class FeedbackEmbedding(Base):
    __tablename__ = "feedback_embeddings"
    __table_args__ = (
        UniqueConstraint("feedback_id", "model_name", name="uq_embedding_feedback_model"),
        Index("ix_embedding_workspace_model", "workspace_id", "model_name"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    workspace_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False
    )
    feedback_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("feedback.id", ondelete="CASCADE"), nullable=False
    )
    model_name: Mapped[str] = mapped_column(String(100), nullable=False)
    dimensions: Mapped[int] = mapped_column(Integer, nullable=False)
    vector: Mapped[list[float]] = mapped_column(EmbeddingVector(None), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    feedback: Mapped["Feedback"] = relationship(back_populates="embeddings")


class Classification(Base, TimestampMixin):
    __tablename__ = "classifications"
    __table_args__ = (
        UniqueConstraint("feedback_id", name="uq_classification_feedback"),
        Index("ix_classification_workspace_cat", "workspace_id", "category"),
        Index("ix_classification_workspace_sent", "workspace_id", "sentiment"),
        Index("ix_classification_workspace_urg", "workspace_id", "urgency"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    workspace_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False
    )
    feedback_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("feedback.id", ondelete="CASCADE"), nullable=False
    )
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    sentiment: Mapped[str] = mapped_column(String(32), nullable=False)
    product_area: Mapped[str] = mapped_column(String(100), nullable=False)
    urgency: Mapped[str] = mapped_column(String(32), nullable=False)
    summary: Mapped[str] = mapped_column(String(400), nullable=False)
    evidence_excerpt: Mapped[str] = mapped_column(Text, nullable=False)
    review_status: Mapped[str] = mapped_column(String(32), default="unreviewed", nullable=False)
    model_name: Mapped[str] = mapped_column(String(100), nullable=False)
    prompt_version: Mapped[str] = mapped_column(String(32), nullable=False)
    is_demo_output: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    human_corrected: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    corrected_by_user_id: Mapped[str | None] = mapped_column(String(36), nullable=True)

    feedback: Mapped["Feedback"] = relationship(back_populates="classification")


class Theme(Base, TimestampMixin):
    __tablename__ = "themes"
    __table_args__ = (Index("ix_themes_workspace", "workspace_id"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    workspace_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    product_area: Mapped[str] = mapped_column(String(100), default="General", nullable=False)
    centroid_vector: Mapped[list[float] | None] = mapped_column(
        EmbeddingVector(None), nullable=True
    )
    embedding_model: Mapped[str | None] = mapped_column(String(100), nullable=True)
    similarity_threshold: Mapped[float] = mapped_column(Float, default=0.42, nullable=False)
    clustering_method: Mapped[str] = mapped_column(
        String(64), default="greedy_cosine_centroid_v1", nullable=False
    )
    is_manual: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    first_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    feedback_links: Mapped[list["ThemeFeedback"]] = relationship(
        back_populates="theme", cascade="all, delete-orphan"
    )
    insights: Mapped[list["Insight"]] = relationship(back_populates="theme")


class ThemeFeedback(Base):
    __tablename__ = "theme_feedback"
    __table_args__ = (
        UniqueConstraint("theme_id", "feedback_id", name="uq_theme_feedback"),
        Index("ix_theme_feedback_feedback", "feedback_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    theme_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("themes.id", ondelete="CASCADE"), nullable=False
    )
    feedback_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("feedback.id", ondelete="CASCADE"), nullable=False
    )
    similarity_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    is_representative: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    theme: Mapped["Theme"] = relationship(back_populates="feedback_links")
    feedback: Mapped["Feedback"] = relationship(back_populates="theme_links")
