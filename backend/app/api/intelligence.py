from fastapi import APIRouter, BackgroundTasks, Depends, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import (
    WorkspaceContext,
    get_workspace_context,
    get_writable_workspace_context,
)
from app.core.config import get_settings
from app.core.database import SessionLocal, get_db
from app.core.exceptions import not_found
from app.core.security import utcnow
from app.models.ai_ops import AIJob
from app.models.feedback import Feedback, Theme, ThemeFeedback
from app.models.product import Insight, InsightEvidence
from app.schemas.domain import (
    AIJobOut,
    ClusterRunRequest,
    InsightGenerateRequest,
    InsightOut,
    InsightReviewRequest,
    InsightUpdate,
    RunClassificationRequest,
    ThemeMergeRequest,
    ThemeOut,
    ThemeSplitRequest,
    ThemeUpdate,
)
from app.services.audit import log_audit_event
from app.services.pipeline_service import (
    execute_classification_job,
    list_themes,
    merge_themes,
    run_clustering_pipeline,
    serialize_theme,
    split_theme,
)
from app.services.product_service import (
    generate_insights_from_themes,
    list_insights,
    serialize_insight,
)

router = APIRouter(tags=["AI Pipeline, Themes & Insights"])


def _run_job_bg(job_id: str, workspace_id: str, feedback_ids: list[str] | None, only_unclassified: bool):
    db = SessionLocal()
    try:
        execute_classification_job(db, job_id, workspace_id, feedback_ids, only_unclassified)
    finally:
        db.close()


@router.post("/classifications/run", response_model=AIJobOut, status_code=status.HTTP_202_ACCEPTED)
def run_classifications(
    payload: RunClassificationRequest,
    background_tasks: BackgroundTasks,
    ctx: WorkspaceContext = Depends(get_writable_workspace_context),
    db: Session = Depends(get_db),
):
    job = AIJob(
        workspace_id=ctx.workspace.id,
        job_type="classification",
        status="queued",
        created_by_user_id=ctx.user.id,
    )
    db.add(job)
    db.commit()
    db.refresh(job)

    settings = get_settings()
    if payload.sync or settings.run_jobs_sync:
        job = execute_classification_job(
            db, job.id, ctx.workspace.id, payload.feedback_ids, payload.only_unclassified
        )
    else:
        background_tasks.add_task(
            _run_job_bg, job.id, ctx.workspace.id, payload.feedback_ids, payload.only_unclassified
        )
    return AIJobOut.model_validate(job)


@router.get("/jobs/{job_id}", response_model=AIJobOut)
def get_job_status(
    job_id: str,
    ctx: WorkspaceContext = Depends(get_workspace_context),
    db: Session = Depends(get_db),
):
    job = db.scalar(
        select(AIJob).where(AIJob.id == job_id, AIJob.workspace_id == ctx.workspace.id)
    )
    if not job:
        raise not_found("AIJob")
    return AIJobOut.model_validate(job)


# --- Themes ---


@router.get("/themes", response_model=list[ThemeOut])
def get_themes(
    ctx: WorkspaceContext = Depends(get_workspace_context),
    db: Session = Depends(get_db),
):
    return list_themes(db, ctx.workspace.id)


@router.post("/themes/cluster", response_model=list[ThemeOut])
def cluster_themes(
    payload: ClusterRunRequest,
    ctx: WorkspaceContext = Depends(get_writable_workspace_context),
    db: Session = Depends(get_db),
):
    return run_clustering_pipeline(
        db,
        ctx.workspace.id,
        ctx.user.id,
        similarity_threshold=payload.similarity_threshold,
        min_cluster_size=payload.min_cluster_size,
        replace_auto_themes=payload.replace_auto_themes,
    )


@router.post("/themes/merge", response_model=ThemeOut)
def post_merge_themes(
    payload: ThemeMergeRequest,
    ctx: WorkspaceContext = Depends(get_writable_workspace_context),
    db: Session = Depends(get_db),
):
    return merge_themes(
        db,
        ctx.workspace.id,
        ctx.user.id,
        payload.source_theme_id,
        payload.target_theme_id,
        payload.new_name,
    )


@router.get("/themes/{theme_id}", response_model=ThemeOut)
def get_theme_detail(
    theme_id: str,
    ctx: WorkspaceContext = Depends(get_workspace_context),
    db: Session = Depends(get_db),
):
    theme = db.scalar(
        select(Theme)
        .options(
            selectinload(Theme.feedback_links)
            .selectinload(ThemeFeedback.feedback)
            .selectinload(Feedback.classification)
        )
        .where(Theme.id == theme_id, Theme.workspace_id == ctx.workspace.id)
    )
    if not theme:
        raise not_found("Theme")
    return serialize_theme(theme)


@router.patch("/themes/{theme_id}", response_model=ThemeOut)
def patch_theme(
    theme_id: str,
    payload: ThemeUpdate,
    ctx: WorkspaceContext = Depends(get_writable_workspace_context),
    db: Session = Depends(get_db),
):
    theme = db.scalar(
        select(Theme).where(Theme.id == theme_id, Theme.workspace_id == ctx.workspace.id)
    )
    if not theme:
        raise not_found("Theme")
    data = payload.model_dump(exclude_unset=True)
    for k, v in data.items():
        setattr(theme, k, v)
    theme.is_manual = True
    db.commit()
    loaded = db.scalar(
        select(Theme)
        .options(
            selectinload(Theme.feedback_links)
            .selectinload(ThemeFeedback.feedback)
            .selectinload(Feedback.classification)
        )
        .where(Theme.id == theme_id)
    )
    return serialize_theme(loaded)


@router.post("/themes/{theme_id}/split", response_model=ThemeOut)
def post_split_theme(
    theme_id: str,
    payload: ThemeSplitRequest,
    ctx: WorkspaceContext = Depends(get_writable_workspace_context),
    db: Session = Depends(get_db),
):
    return split_theme(
        db,
        ctx.workspace.id,
        ctx.user.id,
        theme_id,
        payload.new_theme_name,
        payload.new_theme_description,
        payload.feedback_ids,
    )


# --- Insights ---


@router.get("/insights", response_model=list[InsightOut])
def get_insights(
    status_filter: str | None = Query(default=None, alias="status"),
    ctx: WorkspaceContext = Depends(get_workspace_context),
    db: Session = Depends(get_db),
):
    return list_insights(db, ctx.workspace.id, status_filter)


@router.post("/insights/generate", response_model=list[InsightOut])
def post_generate_insights(
    payload: InsightGenerateRequest,
    ctx: WorkspaceContext = Depends(get_writable_workspace_context),
    db: Session = Depends(get_db),
):
    return generate_insights_from_themes(db, ctx.workspace.id, ctx.user.id, payload.theme_ids)


@router.patch("/insights/{insight_id}", response_model=InsightOut)
def patch_insight(
    insight_id: str,
    payload: InsightUpdate,
    ctx: WorkspaceContext = Depends(get_writable_workspace_context),
    db: Session = Depends(get_db),
):
    ins = db.scalar(
        select(Insight).where(Insight.id == insight_id, Insight.workspace_id == ctx.workspace.id)
    )
    if not ins:
        raise not_found("Insight")
    data = payload.model_dump(exclude_unset=True)
    for k, v in data.items():
        setattr(ins, k, v)
    log_audit_event(
        db,
        workspace_id=ctx.workspace.id,
        user_id=ctx.user.id,
        action="insight.edited",
        entity_type="insight",
        entity_id=ins.id,
    )
    db.commit()
    loaded = db.scalar(
        select(Insight)
        .options(
            selectinload(Insight.theme),
            selectinload(Insight.evidence_items).selectinload(InsightEvidence.feedback),
        )
        .where(Insight.id == ins.id)
    )
    return serialize_insight(loaded)


@router.post("/insights/{insight_id}/approve", response_model=InsightOut)
def approve_insight(
    insight_id: str,
    payload: InsightReviewRequest = InsightReviewRequest(),
    ctx: WorkspaceContext = Depends(get_writable_workspace_context),
    db: Session = Depends(get_db),
):
    ins = db.scalar(
        select(Insight).where(Insight.id == insight_id, Insight.workspace_id == ctx.workspace.id)
    )
    if not ins:
        raise not_found("Insight")
    ins.status = "approved"
    ins.review_note = payload.review_note.strip()
    ins.reviewed_by_user_id = ctx.user.id
    ins.reviewed_at = utcnow()
    log_audit_event(
        db,
        workspace_id=ctx.workspace.id,
        user_id=ctx.user.id,
        action="insight.approved",
        entity_type="insight",
        entity_id=ins.id,
    )
    db.commit()
    loaded = db.scalar(
        select(Insight)
        .options(
            selectinload(Insight.theme),
            selectinload(Insight.evidence_items).selectinload(InsightEvidence.feedback),
        )
        .where(Insight.id == ins.id)
    )
    return serialize_insight(loaded)


@router.post("/insights/{insight_id}/reject", response_model=InsightOut)
def reject_insight(
    insight_id: str,
    payload: InsightReviewRequest = InsightReviewRequest(),
    ctx: WorkspaceContext = Depends(get_writable_workspace_context),
    db: Session = Depends(get_db),
):
    ins = db.scalar(
        select(Insight).where(Insight.id == insight_id, Insight.workspace_id == ctx.workspace.id)
    )
    if not ins:
        raise not_found("Insight")
    ins.status = "rejected"
    ins.review_note = payload.review_note.strip()
    ins.reviewed_by_user_id = ctx.user.id
    ins.reviewed_at = utcnow()
    log_audit_event(
        db,
        workspace_id=ctx.workspace.id,
        user_id=ctx.user.id,
        action="insight.rejected",
        entity_type="insight",
        entity_id=ins.id,
    )
    db.commit()
    loaded = db.scalar(
        select(Insight)
        .options(
            selectinload(Insight.theme),
            selectinload(Insight.evidence_items).selectinload(InsightEvidence.feedback),
        )
        .where(Insight.id == ins.id)
    )
    return serialize_insight(loaded)
