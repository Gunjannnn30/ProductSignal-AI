from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.api.deps import AuthContext, get_auth_context, get_current_user
from app.core.config import get_settings
from app.core.database import engine, get_db
from app.core.exceptions import bad_request
from app.core.rate_limit import client_ip, rate_limiter
from app.core.security import CSRF_COOKIE_NAME, SESSION_COOKIE_NAME
from app.models.ai_ops import AIJob, AITrace
from app.models.auth import User, WorkspaceMembership
from app.models.feedback import Feedback, Theme
from app.models.product import PRD, FeatureProposal, Insight, RoadmapItem
from app.schemas import (
    AuthResponse,
    LoginRequest,
    MeResponse,
    RegisterRequest,
    UserOut,
    WorkspaceCreate,
    WorkspaceMemberAdd,
    WorkspaceMemberOut,
    WorkspaceOut,
    WorkspaceUpdate,
)
from app.services.audit import log_audit_event
from app.services.auth_service import (
    add_workspace_member,
    authenticate_user,
    create_workspace,
    list_user_workspaces,
    register_user,
    require_workspace_access,
)

router = APIRouter(tags=["Auth & Workspaces"])


def _set_auth_cookies(response: Response, raw_token: str, csrf_token: str) -> None:
    settings = get_settings()
    max_age = settings.session_expire_hours * 3600
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=raw_token,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        max_age=max_age,
        path="/",
    )
    response.set_cookie(
        key=CSRF_COOKIE_NAME,
        value=csrf_token,
        httponly=False,  # readable by frontend for double-submit header
        secure=settings.cookie_secure,
        samesite="lax",
        max_age=max_age,
        path="/",
    )


def _clear_auth_cookies(response: Response) -> None:
    response.delete_cookie(SESSION_COOKIE_NAME, path="/")
    response.delete_cookie(CSRF_COOKIE_NAME, path="/")


@router.post("/auth/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register(
    payload: RegisterRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    rate_limiter.check(f"register:{client_ip(request)}", get_settings().rate_limit_auth_per_minute)
    user, _ws, raw_token, csrf_token = register_user(db, payload)
    _set_auth_cookies(response, raw_token, csrf_token)
    workspaces = list_user_workspaces(db, user.id)
    return AuthResponse(
        user=UserOut.model_validate(user),
        workspaces=workspaces,
        csrf_token=csrf_token,
        access_token=raw_token,
    )


@router.post("/auth/login", response_model=AuthResponse)
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    rate_limiter.check(f"login:{client_ip(request)}", get_settings().rate_limit_auth_per_minute)
    result = authenticate_user(db, payload.email, payload.password)
    if not result:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )
    user, raw_token, csrf_token = result
    _set_auth_cookies(response, raw_token, csrf_token)
    workspaces = list_user_workspaces(db, user.id)
    return AuthResponse(
        user=UserOut.model_validate(user),
        workspaces=workspaces,
        csrf_token=csrf_token,
        access_token=raw_token,
    )


@router.post("/auth/logout")
def logout(
    response: Response,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    from app.core.security import utcnow

    auth.session.revoked_at = utcnow()
    db.commit()
    _clear_auth_cookies(response)
    return {"ok": True}


@router.get("/auth/me", response_model=MeResponse)
def me(auth: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)):
    settings = get_settings()
    workspaces = list_user_workspaces(db, auth.user.id)
    return MeResponse(
        user=UserOut.model_validate(auth.user),
        workspaces=workspaces,
        csrf_token=auth.session.csrf_token,
        ai_provider=settings.ai_provider,
        ai_model=settings.active_model_name,
        embedding_model=settings.active_embedding_model_name,
        langfuse_enabled=settings.langfuse_enabled,
        database_dialect=engine.dialect.name,
    )


@router.get("/workspaces", response_model=list[WorkspaceOut])
def get_workspaces(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return list_user_workspaces(db, user.id)


@router.post("/workspaces", response_model=WorkspaceOut, status_code=status.HTTP_201_CREATED)
def post_workspace(
    payload: WorkspaceCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return create_workspace(db, user.id, payload.name, payload.description)


@router.patch("/workspaces/{workspace_id}", response_model=WorkspaceOut)
def patch_workspace(
    workspace_id: str,
    payload: WorkspaceUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ws, membership = require_workspace_access(db, user.id, workspace_id, {"owner", "admin"})
    data = payload.model_dump(exclude_unset=True)
    for k, v in data.items():
        setattr(ws, k, v)
    log_audit_event(
        db,
        workspace_id=ws.id,
        user_id=user.id,
        action="workspace.updated",
        entity_type="workspace",
        entity_id=ws.id,
        metadata=data,
    )
    db.commit()
    db.refresh(ws)
    return WorkspaceOut(
        id=ws.id,
        name=ws.name,
        slug=ws.slug,
        description=ws.description,
        is_demo=ws.is_demo,
        role=membership.role,
        allow_external_ai=ws.allow_external_ai,
        ai_provider_override=ws.ai_provider_override,
        created_at=ws.created_at,
    )


@router.get("/workspaces/{workspace_id}/members", response_model=list[WorkspaceMemberOut])
def get_workspace_members(
    workspace_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_workspace_access(db, user.id, workspace_id)
    rows = db.execute(
        select(WorkspaceMembership, User)
        .join(User, WorkspaceMembership.user_id == User.id)
        .where(WorkspaceMembership.workspace_id == workspace_id)
        .order_by(WorkspaceMembership.created_at.asc())
    ).all()
    return [
        WorkspaceMemberOut(
            id=m.id,
            user_id=u.id,
            email=u.email,
            full_name=u.full_name,
            role=m.role,
            created_at=m.created_at,
        )
        for m, u in rows
    ]


@router.post(
    "/workspaces/{workspace_id}/members",
    response_model=WorkspaceMemberOut,
    status_code=status.HTTP_201_CREATED,
)
def post_workspace_member(
    workspace_id: str,
    payload: WorkspaceMemberAdd,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_workspace_access(db, user.id, workspace_id, {"owner", "admin"})
    m = add_workspace_member(db, workspace_id, user.id, payload.email, payload.role)
    added_user = db.get(User, m.user_id)
    return WorkspaceMemberOut(
        id=m.id,
        user_id=added_user.id,
        email=added_user.email,
        full_name=added_user.full_name,
        role=m.role,
        created_at=m.created_at,
    )


@router.delete("/workspaces/{workspace_id}/data")
def delete_workspace_data(
    workspace_id: str,
    confirm: bool = False,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Data deletion workflow: removes all feedback, themes, insights, PRDs, and roadmap items."""
    require_workspace_access(db, user.id, workspace_id, {"owner"})
    if not confirm:
        raise bad_request("Pass confirm=true to delete workspace data.")
    for model in (RoadmapItem, PRD, FeatureProposal, Insight, Theme, Feedback, AITrace, AIJob):
        db.execute(delete(model).where(model.workspace_id == workspace_id))
    log_audit_event(
        db,
        workspace_id=workspace_id,
        user_id=user.id,
        action="workspace.data_deleted",
        entity_type="workspace",
        entity_id=workspace_id,
    )
    db.commit()
    return {"ok": True, "message": "All workspace product data has been deleted."}
