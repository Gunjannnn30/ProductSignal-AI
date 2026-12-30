import csv
import hashlib
import io
import uuid
from datetime import UTC, datetime

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.exceptions import bad_request
from app.core.security import sanitize_csv_cell, utcnow
from app.models.feedback import Classification, Feedback
from app.schemas.domain import (
    ClassificationOut,
    CSVImportResponse,
    CSVPreviewRow,
    FeedbackCreate,
    FeedbackOut,
)
from app.services.audit import log_audit_event

REQUIRED_CSV_COLUMNS = {"feedback_text"}
ALLOWED_SOURCES = {
    "Support ticket",
    "Survey",
    "App review",
    "Interview",
    "Manual entry",
    "Email",
    "Sales call",
    "Community",
}

SAMPLE_CSV_CONTENT = """feedback_id,customer_id,feedback_text,source,created_at,product_area
SYN-101,cust_synth_01,"Mobile login on iOS takes 18 seconds and frequently times out after Face ID verification.",Support ticket,2026-12-01,Authentication
SYN-102,cust_synth_02,"Please add scheduled weekly CSV and PDF exports for executive product reviews.",Feature request,2026-12-03,Analytics & Reporting
SYN-103,cust_synth_03,"Our billing invoice showed a duplicate charge after upgrading from Starter to Pro mid-cycle.",Support ticket,2026-12-05,Billing
SYN-104,cust_synth_04,"Search filters reset whenever I navigate back from a feedback detail view. Very confusing workflow.",Survey,2026-12-07,Search & Filters
SYN-105,cust_synth_05,"The new onboarding checklist saved our PM team hours during setup. Clean and easy to follow!",App review,2026-12-09,Onboarding & UX
"""


def compute_content_hash(text: str, external_id: str | None = None) -> str:
    normalized = " ".join(text.strip().lower().split())
    basis = f"{(external_id or '').strip().lower()}::{normalized}"
    return hashlib.sha256(basis.encode("utf-8")).hexdigest()


def parse_date_safe(raw: str | None) -> datetime:
    if not raw or not raw.strip():
        return utcnow()
    value = raw.strip()
    for fmt in ("%Y-%m-%d", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%dT%H:%M:%SZ", "%m/%d/%Y"):
        try:
            dt = datetime.strptime(value[:19], fmt)
            return dt.replace(tzinfo=UTC)
        except ValueError:
            continue
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return dt if dt.tzinfo else dt.replace(tzinfo=UTC)
    except ValueError:
        return utcnow()


def serialize_feedback(fb: Feedback) -> FeedbackOut:
    cls_out = ClassificationOut.model_validate(fb.classification) if fb.classification else None
    return FeedbackOut(
        id=fb.id,
        workspace_id=fb.workspace_id,
        external_id=fb.external_id,
        customer_id=fb.customer_id,
        customer_segment=fb.customer_segment,
        feedback_text=fb.feedback_text,
        source=fb.source,
        product_area=fb.product_area,
        feedback_date=fb.feedback_date,
        is_synthetic=fb.is_synthetic,
        has_embedding=bool(fb.embeddings),
        classification=cls_out,
        theme_ids=[link.theme_id for link in fb.theme_links],
        created_at=fb.created_at,
    )


def create_feedback_item(
    db: Session,
    workspace_id: str,
    user_id: str,
    payload: FeedbackCreate,
) -> Feedback:
    clean_text = sanitize_csv_cell(payload.feedback_text.strip())
    chash = compute_content_hash(clean_text, payload.external_id)
    dup = db.scalar(
        select(Feedback.id).where(
            Feedback.workspace_id == workspace_id,
            Feedback.content_hash == chash,
        )
    )
    if dup:
        raise bad_request("This feedback item already exists in the workspace.", code="duplicate_feedback")

    item = Feedback(
        workspace_id=workspace_id,
        external_id=sanitize_csv_cell(payload.external_id) if payload.external_id else None,
        customer_id=sanitize_csv_cell(payload.customer_id) if payload.customer_id else None,
        customer_segment=sanitize_csv_cell(payload.customer_segment) if payload.customer_segment else None,
        feedback_text=clean_text,
        content_hash=chash,
        source=payload.source.strip() or "Manual entry",
        product_area=payload.product_area.strip() or "General",
        feedback_date=payload.feedback_date or utcnow(),
        is_synthetic=payload.is_synthetic,
    )
    db.add(item)
    db.flush()
    log_audit_event(
        db,
        workspace_id=workspace_id,
        user_id=user_id,
        action="feedback.created",
        entity_type="feedback",
        entity_id=item.id,
        metadata={"source": item.source},
    )
    db.commit()
    return db.scalar(
        select(Feedback)
        .options(
            selectinload(Feedback.classification),
            selectinload(Feedback.embeddings),
            selectinload(Feedback.theme_links),
        )
        .where(Feedback.id == item.id)
    )


def list_feedback(
    db: Session,
    workspace_id: str,
    *,
    search: str | None = None,
    category: str | None = None,
    sentiment: str | None = None,
    urgency: str | None = None,
    source: str | None = None,
    product_area: str | None = None,
    page: int = 1,
    page_size: int = 25,
) -> tuple[list[FeedbackOut], int]:
    stmt = (
        select(Feedback)
        .outerjoin(Classification, Classification.feedback_id == Feedback.id)
        .where(Feedback.workspace_id == workspace_id)
    )
    if search and search.strip():
        like = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                Feedback.feedback_text.ilike(like),
                Feedback.external_id.ilike(like),
                Feedback.customer_id.ilike(like),
                Feedback.product_area.ilike(like),
            )
        )
    if category:
        stmt = stmt.where(Classification.category == category)
    if sentiment:
        stmt = stmt.where(Classification.sentiment == sentiment)
    if urgency:
        stmt = stmt.where(Classification.urgency == urgency)
    if source:
        stmt = stmt.where(Feedback.source == source)
    if product_area:
        stmt = stmt.where(Feedback.product_area == product_area)

    count_stmt = select(func.count()).select_from(stmt.subquery())
    total = db.scalar(count_stmt) or 0

    rows = (
        db.scalars(
            stmt.options(
                selectinload(Feedback.classification),
                selectinload(Feedback.embeddings),
                selectinload(Feedback.theme_links),
            )
            .order_by(Feedback.feedback_date.desc(), Feedback.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        .unique()
        .all()
    )
    return [serialize_feedback(fb) for fb in rows], total


def process_csv_upload(
    db: Session,
    workspace_id: str,
    user_id: str,
    raw_bytes: bytes,
    *,
    dry_run: bool = False,
    mark_synthetic: bool = False,
    max_rows: int = 2000,
) -> CSVImportResponse:
    try:
        decoded = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise bad_request("CSV file must be UTF-8 encoded.", code="invalid_encoding") from exc

    reader = csv.DictReader(io.StringIO(decoded))
    if not reader.fieldnames:
        raise bad_request("CSV file appears empty or missing a header row.", code="empty_csv")

    normalized_headers = {h.strip().lower() for h in reader.fieldnames if h}
    missing = REQUIRED_CSV_COLUMNS - normalized_headers
    if missing:
        raise bad_request(
            f"Missing required CSV column(s): {', '.join(sorted(missing))}. "
            "Include at least `feedback_text` (suggested: feedback_id, customer_id, feedback_text, source, created_at, product_area).",
            code="missing_columns",
        )

    existing_hashes = set(
        db.scalars(select(Feedback.content_hash).where(Feedback.workspace_id == workspace_id)).all()
    )
    seen_in_file: set[str] = set()
    batch_id = str(uuid.uuid4()) if not dry_run else None

    preview: list[CSVPreviewRow] = []
    errors: list[str] = []
    to_insert: list[Feedback] = []
    valid_rows = 0
    duplicate_count = 0
    error_count = 0
    total_rows = 0

    for row_idx, raw_row in enumerate(reader, start=2):
        total_rows += 1
        if total_rows > max_rows:
            errors.append(f"Row limit exceeded ({max_rows} rows max per upload).")
            break

        row = {(k.strip().lower() if k else ""): (v.strip() if v else "") for k, v in raw_row.items()}
        text = row.get("feedback_text", "")
        external_id = row.get("feedback_id") or None
        customer_id = row.get("customer_id") or None
        source = row.get("source") or "Support ticket"
        area = row.get("product_area") or "General"
        created_raw = row.get("created_at") or None

        if len(text) < 5:
            error_count += 1
            msg = f"Row {row_idx}: feedback_text must be at least 5 characters."
            errors.append(msg)
            if len(preview) < 50:
                preview.append(
                    CSVPreviewRow(
                        row_number=row_idx,
                        feedback_id=external_id,
                        customer_id=customer_id,
                        feedback_text=text,
                        source=source,
                        product_area=area,
                        created_at=created_raw,
                        status="error",
                        error=msg,
                    )
                )
            continue

        if len(text) > 5000:
            error_count += 1
            msg = f"Row {row_idx}: feedback_text exceeds 5000 characters."
            errors.append(msg)
            continue

        safe_text = sanitize_csv_cell(text)
        chash = compute_content_hash(safe_text, external_id)
        if chash in existing_hashes or chash in seen_in_file:
            duplicate_count += 1
            if len(preview) < 50:
                preview.append(
                    CSVPreviewRow(
                        row_number=row_idx,
                        feedback_id=sanitize_csv_cell(external_id) if external_id else None,
                        customer_id=sanitize_csv_cell(customer_id) if customer_id else None,
                        feedback_text=safe_text[:200],
                        source=source,
                        product_area=area,
                        created_at=created_raw,
                        status="duplicate",
                        error="Duplicate record skipped",
                    )
                )
            continue

        seen_in_file.add(chash)
        valid_rows += 1
        if len(preview) < 50:
            preview.append(
                CSVPreviewRow(
                    row_number=row_idx,
                    feedback_id=sanitize_csv_cell(external_id) if external_id else None,
                    customer_id=sanitize_csv_cell(customer_id) if customer_id else None,
                    feedback_text=safe_text[:200],
                    source=sanitize_csv_cell(source)[:64],
                    product_area=sanitize_csv_cell(area)[:100],
                    created_at=created_raw,
                    status="valid",
                )
            )
        if not dry_run:
            to_insert.append(
                Feedback(
                    workspace_id=workspace_id,
                    external_id=sanitize_csv_cell(external_id)[:100] if external_id else None,
                    customer_id=sanitize_csv_cell(customer_id)[:100] if customer_id else None,
                    customer_segment=sanitize_csv_cell(row.get("customer_segment") or None)[:100]
                    if row.get("customer_segment")
                    else None,
                    feedback_text=safe_text,
                    content_hash=chash,
                    source=sanitize_csv_cell(source)[:64] or "Support ticket",
                    product_area=sanitize_csv_cell(area)[:100] or "General",
                    feedback_date=parse_date_safe(created_raw),
                    is_synthetic=mark_synthetic,
                    import_batch_id=batch_id,
                )
            )

    imported_count = 0
    if not dry_run and to_insert:
        db.add_all(to_insert)
        imported_count = len(to_insert)
        log_audit_event(
            db,
            workspace_id=workspace_id,
            user_id=user_id,
            action="feedback.csv_imported",
            entity_type="feedback_batch",
            entity_id=batch_id,
            metadata={
                "imported": imported_count,
                "duplicates": duplicate_count,
                "errors": error_count,
            },
        )
        db.commit()

    return CSVImportResponse(
        batch_id=batch_id,
        total_rows=total_rows,
        valid_rows=valid_rows,
        imported_count=imported_count,
        duplicate_count=duplicate_count,
        error_count=error_count,
        preview=preview,
        errors=errors[:25],
    )
