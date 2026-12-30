from datetime import datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import WorkspaceContext, get_workspace_context
from app.core.database import get_db
from app.services.analytics_service import (
    get_ai_operations_metrics,
    get_analytics_overview,
    get_analytics_trends,
)

router = APIRouter(tags=["Analytics & AI Operations"])


@router.get("/analytics/overview")
def analytics_overview(
    date_from: datetime | None = Query(default=None),
    date_to: datetime | None = Query(default=None),
    ctx: WorkspaceContext = Depends(get_workspace_context),
    db: Session = Depends(get_db),
):
    return get_analytics_overview(db, ctx.workspace.id, date_from, date_to)


@router.get("/analytics/trends")
def analytics_trends(
    date_from: datetime | None = Query(default=None),
    date_to: datetime | None = Query(default=None),
    ctx: WorkspaceContext = Depends(get_workspace_context),
    db: Session = Depends(get_db),
):
    return get_analytics_trends(db, ctx.workspace.id, date_from, date_to)


@router.get("/ai/metrics")
def ai_metrics(
    ctx: WorkspaceContext = Depends(get_workspace_context),
    db: Session = Depends(get_db),
):
    return get_ai_operations_metrics(db, ctx.workspace.id)
