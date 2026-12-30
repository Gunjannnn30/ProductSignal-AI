import re
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import bad_request, conflict, forbidden, not_found
from app.core.security import (
    generate_csrf_token,
    generate_session_token,
    hash_password,
    hash_token,
    session_expiry,
    utcnow,
    verify_password,
)
from app.models.auth import User, UserSession, Workspace, WorkspaceMembership
from app.schemas import RegisterRequest, WorkspaceOut
from app.services.audit import log_audit_event


def slugify(name: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "workspace"
    return f"{base[:48]}-{uuid.uuid4().hex[:6]}"


def register_user(db: Session, payload: RegisterRequest) -> tuple[User, Workspace, str, str]:
    email = payload.email.lower().strip()
    existing = db.scalar(select(User).where(User.email == email))
    if existing:
        raise conflict("An account with this email already exists.", code="email_exists")

    user = User(
        email=email,
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        is_active=True,
    )
    db.add(user)
    db.flush()

    workspace = Workspace(
        name=payload.workspace_name.strip(),
        slug=slugify(payload.workspace_name),
        description="Primary product intelligence workspace",
        is_demo=False,
        allow_external_ai=False,
    )
    db.add(workspace)
    db.flush()

    membership = WorkspaceMembership(
        workspace_id=workspace.id,
        user_id=user.id,
        role="owner",
    )
    db.add(membership)
    log_audit_event(
        db,
        workspace_id=workspace.id,
        user_id=user.id,
        action="workspace.created",
        entity_type="workspace",
        entity_id=workspace.id,
        metadata={"name": workspace.name},
    )

    raw_token, csrf_token = create_session(db, user.id)
    db.commit()
    db.refresh(user)
    db.refresh(workspace)
    return user, workspace, raw_token, csrf_token


def authenticate_user(db: Session, email: str, password: str) -> tuple[User, str, str] | None:
    user = db.scalar(select(User).where(User.email == email.lower().strip()))
    if not user or not user.is_active:
        return None
    if not verify_password(password, user.password_hash):
        return None
    raw_token, csrf_token = create_session(db, user.id)
    db.commit()
    return user, raw_token, csrf_token


def create_session(db: Session, user_id: str) -> tuple[str, str]:
    settings = get_settings()
    raw_token = generate_session_token()
    csrf_token = generate_csrf_token()
    sess = UserSession(
        user_id=user_id,
        token_hash=hash_token(raw_token),
        csrf_token=csrf_token,
        expires_at=session_expiry(settings.session_expire_hours),
    )
    db.add(sess)
    return raw_token, csrf_token


def get_session_by_raw_token(db: Session, raw_token: str) -> UserSession | None:
    if not raw_token:
        return None
    hashed = hash_token(raw_token)
    sess = db.scalar(
        select(UserSession).where(
            UserSession.token_hash == hashed,
            UserSession.revoked_at.is_(None),
        )
    )
    if not sess:
        return None
    expires = sess.expires_at
    now = utcnow()
    if expires.tzinfo is None:
        expires = expires.replace(tzinfo=now.tzinfo)
    if expires <= now:
        return None
    return sess


def revoke_session(db: Session, raw_token: str) -> None:
    sess = get_session_by_raw_token(db, raw_token)
    if sess:
        sess.revoked_at = utcnow()
        db.commit()


def list_user_workspaces(db: Session, user_id: str) -> list[WorkspaceOut]:
    rows = db.execute(
        select(Workspace, WorkspaceMembership.role)
        .join(WorkspaceMembership, Workspace.id == WorkspaceMembership.workspace_id)
        .where(WorkspaceMembership.user_id == user_id)
        .order_by(Workspace.created_at.asc())
    ).all()
    return [
        WorkspaceOut(
            id=ws.id,
            name=ws.name,
            slug=ws.slug,
            description=ws.description,
            is_demo=ws.is_demo,
            role=role,
            allow_external_ai=ws.allow_external_ai,
            ai_provider_override=ws.ai_provider_override,
            created_at=ws.created_at,
        )
        for ws, role in rows
    ]


def require_workspace_access(
    db: Session, user_id: str, workspace_id: str, allowed_roles: set[str] | None = None
) -> tuple[Workspace, WorkspaceMembership]:
    row = db.execute(
        select(Workspace, WorkspaceMembership)
        .join(WorkspaceMembership, Workspace.id == WorkspaceMembership.workspace_id)
        .where(Workspace.id == workspace_id, WorkspaceMembership.user_id == user_id)
    ).first()
    if not row:
        ws_exists = db.scalar(select(Workspace.id).where(Workspace.id == workspace_id))
        if not ws_exists:
            raise not_found("Workspace")
        raise forbidden("You are not a member of this workspace.")
    ws, membership = row
    if allowed_roles and membership.role not in allowed_roles:
        raise forbidden("Insufficient workspace role for this action.")
    return ws, membership


def create_workspace(
    db: Session, user_id: str, name: str, description: str = ""
) -> WorkspaceOut:
    ws = Workspace(
        name=name.strip(),
        slug=slugify(name),
        description=description.strip(),
        is_demo=False,
        allow_external_ai=False,
    )
    db.add(ws)
    db.flush()
    membership = WorkspaceMembership(workspace_id=ws.id, user_id=user_id, role="owner")
    db.add(membership)
    log_audit_event(
        db,
        workspace_id=ws.id,
        user_id=user_id,
        action="workspace.created",
        entity_type="workspace",
        entity_id=ws.id,
        metadata={"name": ws.name},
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


def add_workspace_member(
    db: Session, workspace_id: str, actor_user_id: str, email: str, role: str
) -> WorkspaceMembership:
    user = db.scalar(select(User).where(User.email == email.lower().strip()))
    if not user:
        raise bad_request("No registered user found with that email address.")
    existing = db.scalar(
        select(WorkspaceMembership).where(
            WorkspaceMembership.workspace_id == workspace_id,
            WorkspaceMembership.user_id == user.id,
        )
    )
    if existing:
        raise conflict("User is already a member of this workspace.")
    membership = WorkspaceMembership(
        workspace_id=workspace_id,
        user_id=user.id,
        role=role,
    )
    db.add(membership)
    log_audit_event(
        db,
        workspace_id=workspace_id,
        user_id=actor_user_id,
        action="workspace.member_added",
        entity_type="workspace_membership",
        entity_id=user.id,
        metadata={"role": role},
    )
    db.commit()
    db.refresh(membership)
    return membership
