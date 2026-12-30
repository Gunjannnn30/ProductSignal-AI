from fastapi import APIRouter, Depends, File, Query, UploadFile, status
from fastapi.responses import PlainTextResponse
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import (
    WorkspaceContext,
    get_workspace_context,
    get_writable_workspace_context,
)
from app.core.config import get_settings
from app.core.database import get_db
from app.core.exceptions import bad_request, not_found
from app.models.feedback import Classification, Feedback
from app.schemas.domain import (
    ClassificationOut,
    ClassificationUpdate,
    CSVImportResponse,
    FeedbackCreate,
    FeedbackListResponse,
    FeedbackOut,
)
from app.services.audit import log_audit_event
from app.services.feedback_service import (
    SAMPLE_CSV_CONTENT,
    create_feedback_item,
    list_feedback,
    process_csv_upload,
    serialize_feedback,
)

router = APIRouter(prefix="/feedback", tags=["Feedback"])


@router.get("/sample-csv")
def download_sample_csv():
    return PlainTextResponse(
        content=SAMPLE_CSV_CONTENT,
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="productsignal-sample-feedback.csv"'},
    )


@router.get("", response_model=FeedbackListResponse)
def get_feedback_list(
    search: str | None = Query(default=None),
    category: str | None = Query(default=None),
    sentiment: str | None = Query(default=None),
    urgency: str | None = Query(default=None),
    source: str | None = Query(default=None),
    product_area: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    ctx: WorkspaceContext = Depends(get_workspace_context),
    db: Session = Depends(get_db),
):
    items, total = list_feedback(
        db,
        ctx.workspace.id,
        search=search,
        category=category,
        sentiment=sentiment,
        urgency=urgency,
        source=source,
        product_area=product_area,
        page=page,
        page_size=page_size,
    )
    return FeedbackListResponse(items=items, total=total, page=page, page_size=page_size)


@router.post("", response_model=FeedbackOut, status_code=status.HTTP_201_CREATED)
def post_feedback(
    payload: FeedbackCreate,
    ctx: WorkspaceContext = Depends(get_writable_workspace_context),
    db: Session = Depends(get_db),
):
    fb = create_feedback_item(db, ctx.workspace.id, ctx.user.id, payload)
    return serialize_feedback(fb)


@router.post("/import", response_model=CSVImportResponse)
async def import_feedback_csv(
    file: UploadFile = File(...),
    dry_run: bool = Query(default=False),
    mark_synthetic: bool = Query(default=False),
    ctx: WorkspaceContext = Depends(get_writable_workspace_context),
    db: Session = Depends(get_db),
):
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise bad_request("Only .csv files are accepted.", code="invalid_file_type")
    settings = get_settings()
    raw = await file.read()
    if len(raw) == 0:
        raise bad_request("Uploaded CSV file is empty.", code="empty_file")
    if len(raw) > settings.max_upload_bytes:
        raise bad_request(
            f"File exceeds maximum allowed size of {settings.max_upload_mb} MB.",
            code="file_too_large",
        )
    return process_csv_upload(
        db,
        ctx.workspace.id,
        ctx.user.id,
        raw,
        dry_run=dry_run,
        mark_synthetic=mark_synthetic,
    )


@router.get("/{feedback_id}", response_model=FeedbackOut)
def get_feedback_detail(
    feedback_id: str,
    ctx: WorkspaceContext = Depends(get_workspace_context),
    db: Session = Depends(get_db),
):
    fb = db.scalar(
        select(Feedback)
        .options(
            selectinload(Feedback.classification),
            selectinload(Feedback.embeddings),
            selectinload(Feedback.theme_links),
        )
        .where(Feedback.id == feedback_id, Feedback.workspace_id == ctx.workspace.id)
    )
    if not fb:
        raise not_found("Feedback")
    return serialize_feedback(fb)


@router.patch("/{feedback_id}/classification", response_model=ClassificationOut)
def correct_classification(
    feedback_id: str,
    payload: ClassificationUpdate,
    ctx: WorkspaceContext = Depends(get_writable_workspace_context),
    db: Session = Depends(get_db),
):
    cls = db.scalar(
        select(Classification).where(
            Classification.feedback_id == feedback_id,
            Classification.workspace_id == ctx.workspace.id,
        )
    )
    if not cls:
        raise not_found("Classification")
    updates = payload.model_dump(exclude_unset=True)
    for k, v in updates.items():
        setattr(cls, k, v)
    cls.human_corrected = True
    cls.corrected_by_user_id = ctx.user.id
    if "review_status" not in updates:
        cls.review_status = "corrected"
    log_audit_event(
        db,
        workspace_id=ctx.workspace.id,
        user_id=ctx.user.id,
        action="classification.corrected",
        entity_type="classification",
        entity_id=cls.id,
        metadata={"fields": list(updates.keys())},
    )
    db.commit()
    db.refresh(cls)
    return ClassificationOut.model_validate(cls)


@router.delete("/{feedback_id}")
def delete_feedback(
    feedback_id: str,
    ctx: WorkspaceContext = Depends(get_writable_workspace_context),
    db: Session = Depends(get_db),
):
    fb = db.scalar(
        select(Feedback).where(
            Feedback.id == feedback_id, Feedback.workspace_id == ctx.workspace.id
        )
    )
    if not fb:
        raise not_found("Feedback")
    db.delete(fb)
    log_audit_event(
        db,
        workspace_id=ctx.workspace.id,
        user_id=ctx.user.id,
        action="feedback.deleted",
        entity_type="feedback",
        entity_id=feedback_id,
    )
    db.commit()
    return {"ok": True}
