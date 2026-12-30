from fastapi import APIRouter, Depends, status
from fastapi.responses import PlainTextResponse
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import (
    WorkspaceContext,
    get_workspace_context,
    get_writable_workspace_context,
)
from app.core.database import get_db
from app.core.exceptions import not_found
from app.core.security import utcnow
from app.models.product import PRD, FeatureProposal, PRDVersion, RoadmapItem
from app.schemas.domain import (
    FeatureCreate,
    FeatureOut,
    FeatureUpdate,
    PRDGenerateRequest,
    PRDOut,
    PRDUpdate,
    PRDVersionOut,
    RICEScoreInput,
    RoadmapItemCreate,
    RoadmapItemOut,
    RoadmapItemUpdate,
)
from app.services.audit import log_audit_event
from app.services.product_service import (
    add_rice_score,
    create_feature_proposal,
    create_roadmap_item,
    export_prd_markdown,
    generate_prd_draft,
    serialize_feature,
    serialize_prd,
    serialize_roadmap_item,
    update_prd,
    update_roadmap_item,
)

router = APIRouter(tags=["Features, PRDs & Roadmap"])


# --- Features & RICE ---


@router.get("/features", response_model=list[FeatureOut])
def get_features(
    ctx: WorkspaceContext = Depends(get_workspace_context),
    db: Session = Depends(get_db),
):
    rows = (
        db.scalars(
            select(FeatureProposal)
            .options(selectinload(FeatureProposal.insight), selectinload(FeatureProposal.rice_scores))
            .where(FeatureProposal.workspace_id == ctx.workspace.id)
            .order_by(FeatureProposal.latest_rice_score.desc().nullslast(), FeatureProposal.created_at.desc())
        )
        .unique()
        .all()
    )
    return [serialize_feature(r) for r in rows]


@router.post("/features", response_model=FeatureOut, status_code=status.HTTP_201_CREATED)
def post_feature(
    payload: FeatureCreate,
    ctx: WorkspaceContext = Depends(get_writable_workspace_context),
    db: Session = Depends(get_db),
):
    return create_feature_proposal(db, ctx.workspace.id, ctx.user.id, payload)


@router.patch("/features/{feature_id}", response_model=FeatureOut)
def patch_feature(
    feature_id: str,
    payload: FeatureUpdate,
    ctx: WorkspaceContext = Depends(get_writable_workspace_context),
    db: Session = Depends(get_db),
):
    feat = db.scalar(
        select(FeatureProposal).where(
            FeatureProposal.id == feature_id, FeatureProposal.workspace_id == ctx.workspace.id
        )
    )
    if not feat:
        raise not_found("FeatureProposal")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(feat, k, v)
    db.commit()
    loaded = db.scalar(
        select(FeatureProposal)
        .options(selectinload(FeatureProposal.insight), selectinload(FeatureProposal.rice_scores))
        .where(FeatureProposal.id == feat.id)
    )
    return serialize_feature(loaded)


@router.post("/features/{feature_id}/rice", response_model=FeatureOut)
def score_feature_rice(
    feature_id: str,
    payload: RICEScoreInput,
    ctx: WorkspaceContext = Depends(get_writable_workspace_context),
    db: Session = Depends(get_db),
):
    return add_rice_score(db, ctx.workspace.id, ctx.user.id, feature_id, payload)


# --- PRDs ---


@router.get("/prds", response_model=list[PRDOut])
def get_prds(
    ctx: WorkspaceContext = Depends(get_workspace_context),
    db: Session = Depends(get_db),
):
    rows = db.scalars(
        select(PRD)
        .where(PRD.workspace_id == ctx.workspace.id)
        .order_by(PRD.updated_at.desc())
    ).all()
    return [serialize_prd(db, r) for r in rows]


@router.post("/prds/generate", response_model=PRDOut, status_code=status.HTTP_201_CREATED)
def post_generate_prd(
    payload: PRDGenerateRequest,
    ctx: WorkspaceContext = Depends(get_writable_workspace_context),
    db: Session = Depends(get_db),
):
    return generate_prd_draft(db, ctx.workspace.id, ctx.user.id, payload)


@router.get("/prds/{prd_id}", response_model=PRDOut)
def get_prd_detail(
    prd_id: str,
    ctx: WorkspaceContext = Depends(get_workspace_context),
    db: Session = Depends(get_db),
):
    prd = db.scalar(select(PRD).where(PRD.id == prd_id, PRD.workspace_id == ctx.workspace.id))
    if not prd:
        raise not_found("PRD")
    return serialize_prd(db, prd)


@router.patch("/prds/{prd_id}", response_model=PRDOut)
def patch_prd(
    prd_id: str,
    payload: PRDUpdate,
    ctx: WorkspaceContext = Depends(get_writable_workspace_context),
    db: Session = Depends(get_db),
):
    return update_prd(db, ctx.workspace.id, ctx.user.id, prd_id, payload)


@router.post("/prds/{prd_id}/approve", response_model=PRDOut)
def approve_prd(
    prd_id: str,
    ctx: WorkspaceContext = Depends(get_writable_workspace_context),
    db: Session = Depends(get_db),
):
    prd = db.scalar(select(PRD).where(PRD.id == prd_id, PRD.workspace_id == ctx.workspace.id))
    if not prd:
        raise not_found("PRD")
    prd.status = "approved"
    prd.approved_by_user_id = ctx.user.id
    prd.approved_at = utcnow()
    log_audit_event(
        db,
        workspace_id=ctx.workspace.id,
        user_id=ctx.user.id,
        action="prd.approved",
        entity_type="prd",
        entity_id=prd.id,
    )
    db.commit()
    db.refresh(prd)
    return serialize_prd(db, prd)


@router.get("/prds/{prd_id}/versions", response_model=list[PRDVersionOut])
def get_prd_versions(
    prd_id: str,
    ctx: WorkspaceContext = Depends(get_workspace_context),
    db: Session = Depends(get_db),
):
    prd = db.scalar(select(PRD).where(PRD.id == prd_id, PRD.workspace_id == ctx.workspace.id))
    if not prd:
        raise not_found("PRD")
    versions = db.scalars(
        select(PRDVersion)
        .where(PRDVersion.prd_id == prd.id)
        .order_by(PRDVersion.version_number.desc())
    ).all()
    return [PRDVersionOut.model_validate(v) for v in versions]


@router.get("/prds/{prd_id}/export")
def export_prd(
    prd_id: str,
    ctx: WorkspaceContext = Depends(get_workspace_context),
    db: Session = Depends(get_db),
):
    prd = db.scalar(select(PRD).where(PRD.id == prd_id, PRD.workspace_id == ctx.workspace.id))
    if not prd:
        raise not_found("PRD")
    md = export_prd_markdown(prd)
    safe_name = "".join(c if c.isalnum() or c in "-_" else "-" for c in prd.title.lower())[:60]
    return PlainTextResponse(
        content=md,
        media_type="text/markdown",
        headers={"Content-Disposition": f'attachment; filename="{safe_name or "prd"}.md"'},
    )


# --- Roadmap ---


@router.get("/roadmap", response_model=list[RoadmapItemOut])
def get_roadmap(
    ctx: WorkspaceContext = Depends(get_workspace_context),
    db: Session = Depends(get_db),
):
    rows = (
        db.scalars(
            select(RoadmapItem)
            .options(selectinload(RoadmapItem.insight), selectinload(RoadmapItem.feature))
            .where(RoadmapItem.workspace_id == ctx.workspace.id)
            .order_by(RoadmapItem.position.asc(), RoadmapItem.priority_score.desc().nullslast())
        )
        .unique()
        .all()
    )
    return [serialize_roadmap_item(r) for r in rows]


@router.post("/roadmap", response_model=RoadmapItemOut, status_code=status.HTTP_201_CREATED)
def post_roadmap_item(
    payload: RoadmapItemCreate,
    ctx: WorkspaceContext = Depends(get_writable_workspace_context),
    db: Session = Depends(get_db),
):
    return create_roadmap_item(db, ctx.workspace.id, ctx.user.id, payload)


@router.patch("/roadmap/{item_id}", response_model=RoadmapItemOut)
def patch_roadmap_item(
    item_id: str,
    payload: RoadmapItemUpdate,
    ctx: WorkspaceContext = Depends(get_writable_workspace_context),
    db: Session = Depends(get_db),
):
    return update_roadmap_item(db, ctx.workspace.id, ctx.user.id, item_id, payload)


@router.delete("/roadmap/{item_id}")
def delete_roadmap_item(
    item_id: str,
    ctx: WorkspaceContext = Depends(get_writable_workspace_context),
    db: Session = Depends(get_db),
):
    item = db.scalar(
        select(RoadmapItem).where(
            RoadmapItem.id == item_id, RoadmapItem.workspace_id == ctx.workspace.id
        )
    )
    if not item:
        raise not_found("RoadmapItem")
    db.delete(item)
    log_audit_event(
        db,
        workspace_id=ctx.workspace.id,
        user_id=ctx.user.id,
        action="roadmap.deleted",
        entity_type="roadmap_item",
        entity_id=item_id,
    )
    db.commit()
    return {"ok": True}
