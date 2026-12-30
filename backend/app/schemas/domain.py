from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.schemas import (
    CategoryType,
    ORMBase,
    ReviewStatusType,
    RoadmapStageType,
    SentimentType,
    UrgencyType,
)

# --- Feedback ---


class ClassificationOut(ORMBase):
    id: str
    feedback_id: str
    category: str
    sentiment: str
    product_area: str
    urgency: str
    summary: str
    evidence_excerpt: str
    review_status: str
    model_name: str
    prompt_version: str
    is_demo_output: bool
    human_corrected: bool
    updated_at: datetime


class ClassificationStructuredOutput(BaseModel):
    """Strict structured output schema for AI classification."""

    category: CategoryType
    sentiment: SentimentType
    product_area: str = Field(min_length=1, max_length=80)
    urgency: UrgencyType
    summary: str = Field(min_length=5, max_length=300)
    evidence_excerpt: str = Field(min_length=3, max_length=500)


class ClassificationUpdate(BaseModel):
    category: CategoryType | None = None
    sentiment: SentimentType | None = None
    product_area: str | None = Field(default=None, min_length=1, max_length=80)
    urgency: UrgencyType | None = None
    summary: str | None = Field(default=None, min_length=3, max_length=300)
    review_status: ReviewStatusType | None = "corrected"


class FeedbackCreate(BaseModel):
    feedback_text: str = Field(min_length=5, max_length=5000)
    source: str = Field(default="Manual entry", min_length=1, max_length=64)
    product_area: str = Field(default="General", min_length=1, max_length=100)
    customer_id: str | None = Field(default=None, max_length=100)
    customer_segment: str | None = Field(default=None, max_length=100)
    external_id: str | None = Field(default=None, max_length=100)
    feedback_date: datetime | None = None
    is_synthetic: bool = False


class FeedbackOut(ORMBase):
    id: str
    workspace_id: str
    external_id: str | None
    customer_id: str | None
    customer_segment: str | None
    feedback_text: str
    source: str
    product_area: str
    feedback_date: datetime
    is_synthetic: bool
    has_embedding: bool = False
    classification: ClassificationOut | None = None
    theme_ids: list[str] = Field(default_factory=list)
    created_at: datetime


class FeedbackListResponse(BaseModel):
    items: list[FeedbackOut]
    total: int
    page: int
    page_size: int


class CSVPreviewRow(BaseModel):
    row_number: int
    feedback_id: str | None = None
    customer_id: str | None = None
    feedback_text: str
    source: str
    product_area: str
    created_at: str | None = None
    status: str  # valid | duplicate | error
    error: str | None = None


class CSVImportResponse(BaseModel):
    batch_id: str | None = None
    total_rows: int
    valid_rows: int
    imported_count: int
    duplicate_count: int
    error_count: int
    preview: list[CSVPreviewRow]
    errors: list[str]


class RunClassificationRequest(BaseModel):
    feedback_ids: list[str] | None = None
    only_unclassified: bool = True
    sync: bool = False


# --- Themes ---


class ThemeFeedbackItem(BaseModel):
    id: str
    feedback_text: str
    source: str
    product_area: str
    feedback_date: datetime
    similarity_score: float | None = None
    is_representative: bool = False
    category: str | None = None
    sentiment: str | None = None
    urgency: str | None = None


class ThemeOut(BaseModel):
    id: str
    workspace_id: str
    name: str
    description: str
    product_area: str
    similarity_threshold: float
    clustering_method: str
    is_manual: bool
    feedback_count: int
    first_seen_at: datetime | None
    last_seen_at: datetime | None
    supporting_feedback_ids: list[str]
    representative_feedback: list[ThemeFeedbackItem]
    created_at: datetime


class ClusterRunRequest(BaseModel):
    similarity_threshold: float = Field(default=0.42, ge=0.1, le=0.95)
    min_cluster_size: int = Field(default=1, ge=1, le=20)
    replace_auto_themes: bool = True


class ThemeUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    product_area: str | None = Field(default=None, min_length=1, max_length=100)


class ThemeMergeRequest(BaseModel):
    source_theme_id: str
    target_theme_id: str
    new_name: str | None = Field(default=None, min_length=2, max_length=200)


class ThemeSplitRequest(BaseModel):
    new_theme_name: str = Field(min_length=2, max_length=200)
    new_theme_description: str = Field(default="", max_length=2000)
    feedback_ids: list[str] = Field(min_length=1)


# --- Insights ---


class InsightEvidenceOut(BaseModel):
    id: str
    feedback_id: str
    excerpt: str
    source: str | None = None
    feedback_text: str | None = None
    feedback_date: datetime | None = None


class InsightOut(BaseModel):
    id: str
    workspace_id: str
    theme_id: str | None
    theme_name: str | None = None
    title: str
    problem_statement: str
    observed_facts: str
    ai_suggestion: str
    affected_segment: str
    evidence_count: int
    evidence_coverage: str
    confidence_label: str
    status: str
    review_note: str
    is_demo_output: bool
    model_name: str
    prompt_version: str
    reviewed_at: datetime | None
    evidence_items: list[InsightEvidenceOut] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class InsightGenerateRequest(BaseModel):
    theme_ids: list[str] | None = None


class InsightUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=220)
    problem_statement: str | None = None
    observed_facts: str | None = None
    ai_suggestion: str | None = None
    affected_segment: str | None = None
    review_note: str | None = None


class InsightReviewRequest(BaseModel):
    review_note: str = Field(default="", max_length=2000)


# --- Feature Proposals & RICE ---


class RICEScoreInput(BaseModel):
    reach: float = Field(gt=0, description="Estimated users affected per month")
    impact: float = Field(ge=0.25, le=3.0, description="Impact score: 0.25, 0.5, 1, 2, or 3")
    confidence: float = Field(gt=0, le=1.0, description="Confidence as decimal (0.1 to 1.0)")
    effort: float = Field(gt=0, description="Effort in person-months (> 0)")
    assumptions: str = Field(default="", max_length=2000)
    rationale: str = Field(default="", max_length=2000)
    is_ai_estimate: bool = False


class RICEScoreOut(ORMBase):
    id: str
    feature_id: str
    reach: float
    impact: float
    confidence: float
    effort: float
    score: float
    assumptions: str
    rationale: str
    is_ai_estimate: bool
    created_at: datetime


class FeatureCreate(BaseModel):
    title: str = Field(min_length=3, max_length=220)
    description: str = Field(default="", max_length=4000)
    product_area: str = Field(default="General", max_length=100)
    insight_id: str | None = None


class FeatureUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=220)
    description: str | None = None
    product_area: str | None = None
    status: str | None = None


class FeatureOut(BaseModel):
    id: str
    workspace_id: str
    insight_id: str | None
    insight_title: str | None = None
    title: str
    description: str
    product_area: str
    status: str
    latest_rice_score: float | None
    rice_scores: list[RICEScoreOut] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


# --- PRDs ---


class PRDGenerateRequest(BaseModel):
    insight_id: str | None = None
    feature_id: str | None = None
    title: str | None = Field(default=None, max_length=240)
    additional_context: str = Field(default="", max_length=2000)


class PRDUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=240)
    sections: dict[str, str] | None = None
    change_summary: str = Field(default="Updated PRD sections", max_length=300)


class PRDVersionOut(ORMBase):
    id: str
    prd_id: str
    version_number: int
    title: str
    sections: dict[str, Any]
    change_summary: str
    created_at: datetime


class PRDOut(BaseModel):
    id: str
    workspace_id: str
    insight_id: str | None
    feature_id: str | None
    title: str
    status: str
    current_version: int
    sections: dict[str, str]
    linked_feedback_ids: list[str]
    linked_evidence: list[dict[str, Any]] = Field(default_factory=list)
    is_ai_generated: bool
    is_demo_output: bool
    model_name: str
    prompt_version: str
    approved_at: datetime | None
    created_at: datetime
    updated_at: datetime


# --- Roadmap ---


class RoadmapItemCreate(BaseModel):
    title: str = Field(min_length=3, max_length=220)
    description: str = Field(default="", max_length=3000)
    stage: RoadmapStageType = "next"
    insight_id: str | None = None
    feature_id: str | None = None
    priority_score: float | None = None
    owner: str = Field(default="Unassigned", max_length=120)
    status: str = Field(default="planned", max_length=32)
    dependencies: str = Field(default="", max_length=400)
    target_period: str = Field(default="TBD", max_length=64)
    rationale: str = Field(default="", max_length=2000)


class RoadmapItemUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=220)
    description: str | None = None
    stage: RoadmapStageType | None = None
    position: int | None = None
    priority_score: float | None = None
    owner: str | None = None
    status: str | None = None
    dependencies: str | None = None
    target_period: str | None = None
    rationale: str | None = None


class RoadmapItemOut(BaseModel):
    id: str
    workspace_id: str
    insight_id: str | None
    insight_title: str | None = None
    feature_id: str | None
    feature_title: str | None = None
    title: str
    description: str
    stage: str
    position: int
    priority_score: float | None
    owner: str
    status: str
    dependencies: str
    target_period: str
    rationale: str
    created_at: datetime
    updated_at: datetime


# --- Jobs & AI Ops ---


class AIJobOut(ORMBase):
    id: str
    workspace_id: str
    job_type: str
    status: str
    attempts: int
    max_attempts: int
    total_items: int
    processed_items: int
    failed_items: int
    result_summary: dict[str, Any]
    error_message: str | None
    started_at: datetime | None
    completed_at: datetime | None
    created_at: datetime


class AITraceOut(ORMBase):
    id: str
    job_id: str | None
    operation: str
    provider: str
    model_name: str
    prompt_version: str
    input_ref: str | None
    output_ref: str | None
    status: str
    latency_ms: float
    input_tokens: int | None
    output_tokens: int | None
    estimated_cost_usd: float | None
    error_type: str | None
    langfuse_trace_id: str | None
    created_at: datetime


class InsightStatusSummary(BaseModel):
    pending: int
    approved: int
    rejected: int
    total: int
