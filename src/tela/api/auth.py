from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request, Response, status
from pydantic import BaseModel, Field

from .. import auth
from ..deps import SESSION_COOKIE, Cfg, CurrentPrincipal, Db, client_ip

router = APIRouter(prefix="/api/auth", tags=["auth"])


class LoginBody(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=1024)


@router.post("/login")
def login(body: LoginBody, request: Request, response: Response, db: Db, config: Cfg):
    ip = client_ip(request)
    try:
        session = auth.login(
            db,
            body.username,
            body.password,
            ip=ip,
            user_agent=request.headers.get("user-agent", ""),
            session_hours=config.session_hours,
        )
    except auth.ThrottledError as exc:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, str(exc)) from exc
    except auth.AuthError as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, str(exc)) from exc

    auth.audit(db, "auth.login", user_id=session.user.id, ip=ip)
    response.set_cookie(
        SESSION_COOKIE,
        session.token,
        max_age=config.session_hours * 3600,
        httponly=True,
        secure=config.tls_enabled,
        samesite="strict",
        path="/",
    )
    return {"user": session.user.public(), "csrf": session.csrf_token}


@router.post("/logout")
def logout(principal: CurrentPrincipal, request: Request, response: Response, db: Db):
    auth.logout(db, principal.token)
    auth.audit(db, "auth.logout", user_id=principal.user.id, ip=client_ip(request))
    response.delete_cookie(SESSION_COOKIE, path="/")
    return {"ok": True}


def _impersonator(db, principal) -> dict | None:
    if not principal.impersonator_id:
        return None
    row = db.execute(
        "SELECT id, username FROM users WHERE id = ?", (principal.impersonator_id,)
    ).fetchone()
    return {"id": row["id"], "username": row["username"]} if row else None


@router.get("/me")
def me(principal: CurrentPrincipal, db: Db):
    return {
        "user": principal.user.public(),
        "csrf": principal.csrf_token,
        "impersonator": _impersonator(db, principal),
    }


@router.post("/back")
def back(principal: CurrentPrincipal, request: Request, response: Response, db: Db, config: Cfg):
    """End "sign in as": back to the administrator's or reseller's own account."""
    original = _impersonator(db, principal)
    if original is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "you're signed in as yourself")
    auth.logout(db, principal.token)
    session = auth.create_session(
        db,
        original["id"],
        ip=client_ip(request),
        user_agent=request.headers.get("user-agent", ""),
        session_hours=config.session_hours,
    )
    auth.audit(
        db,
        "auth.back",
        user_id=original["id"],
        ip=client_ip(request),
        detail=principal.user.username,
    )
    response.set_cookie(
        SESSION_COOKIE,
        session.token,
        max_age=config.session_hours * 3600,
        httponly=True,
        secure=config.tls_enabled,
        samesite="strict",
        path="/",
    )
    return {"user": session.user.public(), "csrf": session.csrf_token}
