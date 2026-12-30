from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    JSON,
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

from app.core.database import Base
from app.core.security import utcnow
from app.models.base import TimestampMixin, new_id

if TYPE_CHECKING:
    from app.models.feedback import Feedback, Theme


class Insight(Base, TimestampMixin):
    __tablename__ = "insights"
    __table_args__ = (Index("ix_insights_workspace_status", "workspace_id", "status"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    workspace_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False
    )
    theme_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("themes.id", ondelete="SET NULL"), nullable=True
    )
    title: Mapped[str] = mapped_column(String(220), nullable=False)
    problem_statement: Mapped[str] = mapped_column(Text, nullable=False)
    observed_facts: Mapped[str] = mapped_column(Text, nullable=False)
    ai_suggestion: Mapped[str] = mapped_column(Text, nullable=False)
    affected_segment: Mapped[str] = mapped_column(String(160), default="Unknown", nullable=False)
    evidence_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    evidence_coverage: Mapped[str] = mapped_column(String(32), default="low", nullable=False)
    confidence_label: Mapped[str] = mapped_column(String(32), default="needs_review", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)
    review_note: Mapped[str] = mapped_column(Text, default="", nullable=False)
    reviewed_by_user_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    is_demo_output: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    model_name: Mapped[str] = mapped_column(String(100), default="demo-deterministic-v1", nullable=False)
    prompt_version: Mapped[str] = mapped_column(String(32), default="v1.0.0", nullable=False)

    theme: Mapped["Theme | None"] = relationship(back_populates="insights")
    evidence_items: Mapped[list["InsightEvidence"]] = relationship(
        back_populates="insight", cascade="all, delete-orphan"
    )
    feature_proposals: Mapped[list["FeatureProposal"]] = relationship(back_populates="insight")


class InsightEvidence(Base):
    __tablename__ = "insight_evidence"
    __table_args__ = (UniqueConstraint("insight_id", "feedback_id", name="uq_insight_feedback"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    insight_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("insights.id", ondelete="CASCADE"), nullable=False
    )
    feedback_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("feedback.id", ondelete="CASCADE"), nullable=False
    )
    excerpt: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    insight: Mapped["Insight"] = relationship(back_populates="evidence_items")
    feedback: Mapped["Feedback"] = relationship()


class FeatureProposal(Base, TimestampMixin):
    __tablename__ = "feature_proposals"
    __table_args__ = (Index("ix_features_workspace", "workspace_id"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    workspace_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False
    )
    insight_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("insights.id", ondelete="SET NULL"), nullable=True
    )
    title: Mapped[str] = mapped_column(String(220), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    product_area: Mapped[str] = mapped_column(String(100), default="General", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="proposed", nullable=False)
    latest_rice_score: Mapped[float | None] = mapped_column(Float, nullable=True)

    insight: Mapped["Insight | None"] = relationship(back_populates="feature_proposals")
    rice_scores: Mapped[list["RICEScore"]] = relationship(
        back_populates="feature",
        cascade="all, delete-orphan",
        order_by="RICEScore.created_at.desc()",
    )
    prds: Mapped[list["PRD"]] = relationship(back_populates="feature")
    roadmap_items: Mapped[list["RoadmapItem"]] = relationship(back_populates="feature")


class RICEScore(Base):
    __tablename__ = "rice_scores"
    __table_args__ = (Index("ix_rice_workspace_feature", "workspace_id", "feature_id"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    workspace_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False
    )
    feature_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("feature_proposals.id", ondelete="CASCADE"), nullable=False
    )
    reach: Mapped[float] = mapped_column(Float, nullable=False)
    impact: Mapped[float] = mapped_column(Float, nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    effort: Mapped[float] = mapped_column(Float, nullable=False)
    score: Mapped[float] = mapped_column(Float, nullable=False)
    assumptions: Mapped[str] = mapped_column(Text, default="", nullable=False)
    rationale: Mapped[str] = mapped_column(Text, default="", nullable=False)
    is_ai_estimate: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_by_user_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    feature: Mapped["FeatureProposal"] = relationship(back_populates="rice_scores")


class PRD(Base, TimestampMixin):
    __tablename__ = "prds"
    __table_args__ = (Index("ix_prds_workspace", "workspace_id"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    workspace_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False
    )
    insight_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("insights.id", ondelete="SET NULL"), nullable=True
    )
    feature_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("feature_proposals.id", ondelete="SET NULL"), nullable=True
    )
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="draft", nullable=False)
    current_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    sections: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    linked_feedback_ids: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    is_ai_generated: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_demo_output: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    model_name: Mapped[str] = mapped_column(String(100), default="demo-deterministic-v1", nullable=False)
    prompt_version: Mapped[str] = mapped_column(String(32), default="v1.0.0", nullable=False)
    approved_by_user_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    insight: Mapped["Insight | None"] = relationship()
    feature: Mapped["FeatureProposal | None"] = relationship(back_populates="prds")
    versions: Mapped[list["PRDVersion"]] = relationship(
        back_populates="prd",
        cascade="all, delete-orphan",
        order_by="PRDVersion.version_number.desc()",
    )


class PRDVersion(Base):
    __tablename__ = "prd_versions"
    __table_args__ = (UniqueConstraint("prd_id", "version_number", name="uq_prd_version"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    prd_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("prds.id", ondelete="CASCADE"), nullable=False
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    sections: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    change_summary: Mapped[str] = mapped_column(String(300), default="", nullable=False)
    created_by_user_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    prd: Mapped["PRD"] = relationship(back_populates="versions")


class RoadmapItem(Base, TimestampMixin):
    __tablename__ = "roadmap_items"
    __table_args__ = (Index("ix_roadmap_workspace_stage", "workspace_id", "stage"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    workspace_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False
    )
    insight_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("insights.id", ondelete="SET NULL"), nullable=True
    )
    feature_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("feature_proposals.id", ondelete="SET NULL"), nullable=True
    )
    title: Mapped[str] = mapped_column(String(220), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    stage: Mapped[str] = mapped_column(String(16), default="next", nullable=False)  # now|next|later
    position: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    priority_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    owner: Mapped[str] = mapped_column(String(120), default="Unassigned", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="planned", nullable=False)
    dependencies: Mapped[str] = mapped_column(String(400), default="", nullable=False)
    target_period: Mapped[str] = mapped_column(String(64), default="TBD", nullable=False)
    rationale: Mapped[str] = mapped_column(Text, default="", nullable=False)

    insight: Mapped["Insight | None"] = relationship()
    feature: Mapped["FeatureProposal | None"] = relationship(back_populates="roadmap_items")
