from dataclasses import dataclass

from fastapi import Depends, Header, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.exceptions import forbidden
from app.core.security import (
    CSRF_COOKIE_NAME,
    CSRF_HEADER_NAME,
    SESSION_COOKIE_NAME,
    verify_csrf_token,
)
from app.models.auth import User, UserSession, Workspace, WorkspaceMembership
from app.services.auth_service import (
    get_session_by_raw_token,
    list_user_workspaces,
    require_workspace_access,
)


@dataclass
class AuthContext:
    user: User
    session: UserSession
    used_cookie: bool


@dataclass
class WorkspaceContext:
    user: User
    workspace: Workspace
    membership: WorkspaceMembership


def _extract_token(request: Request, authorization: str | None) -> tuple[str | None, bool]:
    if authorization and authorization.lower().startswith("bearer "):
        return authorization.split(" ", 1)[1].strip(), False
    cookie_token = request.cookies.get(SESSION_COOKIE_NAME)
    if cookie_token:
        return cookie_token, True
    return None, False


def get_auth_context(
    request: Request,
    db: Session = Depends(get_db),
    authorization: str | None = Header(default=None),
) -> AuthContext:
    raw_token, used_cookie = _extract_token(request, authorization)
    if not raw_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
        )
    sess = get_session_by_raw_token(db, raw_token)
    if not sess:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired or invalid.",
        )
    user = db.get(User, sess.user_id)
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account inactive.",
        )

    # CSRF check for cookie-authenticated state-changing requests
    if used_cookie and request.method in ("POST", "PUT", "PATCH", "DELETE"):
        csrf_cookie = request.cookies.get(CSRF_COOKIE_NAME)
        csrf_header = request.headers.get(CSRF_HEADER_NAME)
        if not verify_csrf_token(csrf_cookie, csrf_header) or not verify_csrf_token(
            sess.csrf_token, csrf_header
        ):
            raise forbidden("Invalid or missing CSRF token.")

    return AuthContext(user=user, session=sess, used_cookie=used_cookie)


def get_current_user(auth: AuthContext = Depends(get_auth_context)) -> User:
    return auth.user


def get_workspace_context(
    workspace_id: str | None = Query(default=None),
    x_workspace_id: str | None = Header(default=None),
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> WorkspaceContext:
    chosen_id = workspace_id or x_workspace_id
    if not chosen_id:
        workspaces = list_user_workspaces(db, auth.user.id)
        if not workspaces:
            raise forbidden("User has no authorized workspaces.")
        chosen_id = workspaces[0].id
    ws, membership = require_workspace_access(db, auth.user.id, chosen_id)
    return WorkspaceContext(user=auth.user, workspace=ws, membership=membership)


def get_writable_workspace_context(
    ctx: WorkspaceContext = Depends(get_workspace_context),
) -> WorkspaceContext:
    """Enforce read-only restriction for `viewer` workspace members."""
    if ctx.membership.role == "viewer":
        raise forbidden("Viewers have read-only access and cannot modify workspace data.")
    return ctx
