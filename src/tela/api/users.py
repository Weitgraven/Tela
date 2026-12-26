"""Accounts and hosting packages.

Administrators manage every account; a reseller manages their own clients.
Everyone can see their own package and change their own password."""

from __future__ import annotations

import sqlite3
import time
from typing import Any

from fastapi import APIRouter, HTTPException, Request, Response, status
from pydantic import BaseModel, Field

from .. import accounts, auth
from ..accounts import LIMITS
from ..deps import (
    SESSION_COOKIE,
    Agent,
    Cfg,
    CurrentPrincipal,
    Db,
    ManagerPrincipal,
    Principal,
    client_ip,
)
from .common import call_agent

router = APIRouter(prefix="/api", tags=["users"])


class Limits(BaseModel):
    websites: int | None = Field(default=None, ge=0, le=100000)
    databases: int | None = Field(default=None, ge=0, le=100000)
    mailboxes: int | None = Field(default=None, ge=0, le=1000000)
    users: int | None = Field(default=None, ge=0, le=100000)


class PackageBody(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    limits: Limits = Limits()


class PackageUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=60)
    limits: Limits | None = None


class UserBody(BaseModel):
    username: str = Field(min_length=2, max_length=32)
    password: str | None = Field(default=None, max_length=1024)
    role: str = Field(default="user", pattern="^(admin|reseller|user)$")
    package_id: int | None = None
    parent_id: int | None = None
    email: str | None = Field(default=None, max_length=254)


class UserUpdate(BaseModel):
    package_id: int | None = None
    clear_package: bool = False
    email: str | None = Field(default=None, max_length=254)
    password: str | None = Field(default=None, max_length=1024)
    new_password: bool = False
    role: str | None = Field(default=None, pattern="^(admin|reseller|user)$")


class SuspendBody(BaseModel):
    suspended: bool


class PasswordBody(BaseModel):
    current_password: str = Field(min_length=1, max_length=1024)
    new_password: str = Field(min_length=1, max_length=1024)


def _audit(
    db: sqlite3.Connection, request: Request, principal: Principal, event: str, detail: str
) -> None:
    auth.audit(db, event, user_id=principal.user.id, ip=client_ip(request), detail=detail)


def _email(value: str | None) -> str | None:
    if not value:
        return None
    value = value.strip()
    if "@" not in value or len(value) < 3 or any(c.isspace() for c in value):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "invalid email address")
    return value


def _target(db: sqlite3.Connection, principal: Principal, user_id: int) -> accounts.Account:
    """An account this user manages (not themselves)."""
    account = accounts.get_account(db, user_id)
    if account is None or not principal.manages(account.id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "no such user")
    if principal.user.role == "reseller" and account.parent_id != principal.user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "no such user")
    return account


def _package_owner(principal: Principal) -> int | None:
    """Whose packages this user works with: administrators share theirs."""
    return None if principal.is_admin else principal.user.id


def _check_package(db: sqlite3.Connection, package_id: int | None, parent_id: int | None) -> None:
    """A client of a reseller gets one of that reseller's packages; everyone else
    one of the administrators'."""
    if package_id is None:
        return
    row = accounts.package_row(db, package_id)
    if row is None or row["owner_id"] != parent_id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "choose one of the available packages")


def _user_view(
    row: sqlite3.Row, packages: dict[int, sqlite3.Row], names: dict[int, str]
) -> dict[str, Any]:
    package = packages.get(row["package_id"]) if row["package_id"] else None
    return {
        "id": row["id"],
        "username": row["username"],
        "role": row["role"],
        "email": row["email"],
        "suspended": bool(row["disabled"]),
        "created_at": row["created_at"],
        "last_login_at": row["last_login_at"],
        "parent": {"id": row["parent_id"], "username": names.get(row["parent_id"])}
        if row["parent_id"]
        else None,
        "package": {
            "id": package["id"],
            "name": package["name"],
            "limits": {k: package[f"max_{k}"] for k in LIMITS},
        }
        if package
        else None,
    }


def sync_suspensions(db: sqlite3.Connection, agent: Agent, user_ids: set[int]) -> None:
    """Take these accounts' websites offline if the account or its reseller is
    suspended, and back online otherwise."""
    rows = db.execute(
        "SELECT w.domain, w.owner_id, u.disabled OR COALESCE(p.disabled, 0) AS off"
        " FROM websites w JOIN users u ON u.id = w.owner_id"
        " LEFT JOIN users p ON p.id = u.parent_id"
    ).fetchall()
    for off in (True, False):
        domains = [r["domain"] for r in rows if r["owner_id"] in user_ids and bool(r["off"]) == off]
        if domains:
            call_agent(
                agent, "website.suspend", {"domains": domains, "suspended": off}, timeout=120
            )


# ---------------------------------------------------------------------------
# Users
# ---------------------------------------------------------------------------


@router.get("/users")
def list_users(principal: ManagerPrincipal, db: Db, agent: Agent):
    rows = db.execute("SELECT * FROM users ORDER BY username").fetchall()
    names = {r["id"]: r["username"] for r in rows}
    children: dict[int, set[int]] = {}
    for r in rows:
        if r["parent_id"]:
            children.setdefault(r["parent_id"], set()).add(r["id"])
    packages = {r["id"]: r for r in db.execute("SELECT * FROM packages")}
    counts = accounts.own_counts(db, agent)
    result = []
    for r in rows:
        if principal.is_admin or r["parent_id"] == principal.user.id:
            view = _user_view(r, packages, names)
            ids = {r["id"]} | (children.get(r["id"], set()) if r["role"] == "reseller" else set())
            view["usage"] = accounts.total(counts, ids)
            result.append(view)
    return {"users": result}


@router.post("/users", status_code=status.HTTP_201_CREATED)
def create_user(
    body: UserBody, request: Request, principal: ManagerPrincipal, db: Db, agent: Agent
):
    if principal.is_admin:
        role = body.role
        parent_id = body.parent_id if role == "user" else None
        if parent_id is not None:
            parent = accounts.get_account(db, parent_id)
            if parent is None or parent.role != "reseller":
                raise HTTPException(status.HTTP_400_BAD_REQUEST, "the parent must be a reseller")
    else:
        role, parent_id = "user", principal.user.id
        if body.role != "user":
            raise HTTPException(status.HTTP_403_FORBIDDEN, "resellers create client accounts")
    _check_package(db, body.package_id, parent_id)
    if role == "admin" and body.package_id is not None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "administrators have no package")
    if parent_id is not None:
        accounts.check_limit(db, agent, parent_id, "users")
    generated = not body.password
    password = body.password or auth.generate_password()
    try:
        user = auth.create_user(db, body.username, password, role)
    except auth.AuthError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    db.execute(
        "UPDATE users SET package_id = ?, parent_id = ?, email = ? WHERE id = ?",
        (body.package_id, parent_id, _email(body.email), user.id),
    )
    _audit(db, request, principal, "user.create", f"{user.username} ({role})")
    result: dict[str, Any] = {"id": user.id, "username": user.username, "role": role}
    if generated:
        result["password"] = password  # shown once
    return result


@router.patch("/users/{user_id}")
def update_user(
    user_id: int, body: UserUpdate, request: Request, principal: ManagerPrincipal, db: Db
):
    account = _target(db, principal, user_id)
    changed = []
    result: dict[str, Any] = {"id": account.id}
    if body.role is not None and body.role != account.role:
        if not principal.is_admin or account.id == principal.user.id:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "you can't change this role")
        if account.role == "reseller" and accounts.clients(db, account.id):
            raise HTTPException(
                status.HTTP_400_BAD_REQUEST, "move or delete this reseller's clients first"
            )
        if body.role != "user" and account.parent_id is not None:
            raise HTTPException(
                status.HTTP_400_BAD_REQUEST, "a reseller's client can only be a user"
            )
        package = None if body.role == "admin" else account.package_id
        db.execute(
            "UPDATE users SET role = ?, package_id = ? WHERE id = ?",
            (body.role, package, account.id),
        )
        db.execute("DELETE FROM sessions WHERE user_id = ?", (account.id,))
        changed.append("role")
    if body.package_id is not None or body.clear_package:
        role = body.role or account.role
        if role == "admin":
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "administrators have no package")
        package_id = None if body.clear_package else body.package_id
        _check_package(db, package_id, account.parent_id)
        db.execute("UPDATE users SET package_id = ? WHERE id = ?", (package_id, account.id))
        changed.append("package")
    if body.email is not None:
        db.execute("UPDATE users SET email = ? WHERE id = ?", (_email(body.email), account.id))
        changed.append("email")
    if body.password or body.new_password:
        password = body.password or auth.generate_password()
        try:
            auth.set_password(db, account.username, password)
        except auth.AuthError as exc:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
        if not body.password:
            result["password"] = password  # shown once
        changed.append("password")
    _audit(
        db,
        request,
        principal,
        "user.update",
        f"{account.username}: {', '.join(changed) or 'nothing'}",
    )
    return result


@router.post("/users/{user_id}/suspend")
def suspend_user(
    user_id: int,
    body: SuspendBody,
    request: Request,
    principal: ManagerPrincipal,
    db: Db,
    agent: Agent,
):
    account = _target(db, principal, user_id)
    if account.id == principal.user.id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "you can't suspend yourself")
    if account.role == "admin":
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "administrators can't be suspended")
    affected = {account.id} | accounts.clients(db, account.id)
    db.execute("UPDATE users SET disabled = ? WHERE id = ?", (int(body.suspended), account.id))
    if body.suspended:
        marks = ",".join("?" * len(affected))
        db.execute(f"DELETE FROM sessions WHERE user_id IN ({marks})", tuple(affected))  # noqa: S608
    sync_suspensions(db, agent, affected)
    _audit(
        db,
        request,
        principal,
        "user.suspend" if body.suspended else "user.unsuspend",
        account.username,
    )
    return {"id": account.id, "suspended": body.suspended}


@router.delete("/users/{user_id}")
def delete_user(user_id: int, request: Request, principal: ManagerPrincipal, db: Db):
    account = _target(db, principal, user_id)
    if account.id == principal.user.id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "you can't delete yourself")
    owned = []
    for table, what in (
        ("websites", "websites"),
        ("mail_domains", "mail domains"),
        ("dns_zones", "DNS zones"),
    ):
        n = db.execute(
            f"SELECT COUNT(*) FROM {table} WHERE owner_id = ?",  # noqa: S608
            (account.id,),
        ).fetchone()[0]
        if n:
            owned.append(f"{n} {what}")
    clients = accounts.clients(db, account.id)
    if clients:
        owned.append(f"{len(clients)} clients")
    if owned:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            f"{account.username} still has {', '.join(owned)}: delete or move them first",
        )
    if account.role == "admin":
        admins = db.execute("SELECT COUNT(*) FROM users WHERE role = 'admin'").fetchone()[0]
        if admins <= 1:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "this is the last administrator")
    db.execute("UPDATE users SET package_id = NULL WHERE id = ?", (account.id,))
    db.execute("DELETE FROM packages WHERE owner_id = ?", (account.id,))
    db.execute("UPDATE audit_log SET user_id = NULL WHERE user_id = ?", (account.id,))
    db.execute("DELETE FROM users WHERE id = ?", (account.id,))
    _audit(db, request, principal, "user.delete", account.username)
    return {"id": account.id, "username": account.username}


@router.post("/users/{user_id}/impersonate")
def impersonate(
    user_id: int,
    request: Request,
    response: Response,
    principal: ManagerPrincipal,
    db: Db,
    config: Cfg,
):
    """Sign in as a client to see what they see. "Back" returns to your own account."""
    account = _target(db, principal, user_id)
    if account.id == principal.user.id or account.role == "admin":
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "you can't sign in as this account")
    if account.disabled:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "this account is suspended")
    original = principal.impersonator_id or principal.user.id
    session = auth.create_session(
        db,
        account.id,
        ip=client_ip(request),
        user_agent=request.headers.get("user-agent", ""),
        session_hours=1,
        impersonator_id=original,
    )
    auth.logout(db, principal.token)
    _audit(db, request, principal, "user.impersonate", account.username)
    response.set_cookie(
        SESSION_COOKIE,
        session.token,
        max_age=3600,
        httponly=True,
        secure=config.tls_enabled,
        samesite="strict",
        path="/",
    )
    return {"user": session.user.public(), "csrf": session.csrf_token}


# ---------------------------------------------------------------------------
# Packages
# ---------------------------------------------------------------------------


@router.get("/packages")
def list_packages(principal: ManagerPrincipal, db: Db):
    owner = _package_owner(principal)
    used: dict[int, int] = {}
    for r in db.execute("SELECT package_id FROM users WHERE package_id IS NOT NULL"):
        used[r["package_id"]] = used.get(r["package_id"], 0) + 1
    rows = accounts.packages_for(db, owner)
    result = {"packages": [accounts.package_public(r, used.get(r["id"], 0)) for r in rows]}
    if principal.is_admin:
        # Resellers' packages, so clients of a reseller can be given one.
        result["reseller_packages"] = [
            accounts.package_public(r, used.get(r["id"], 0))
            for r in db.execute("SELECT * FROM packages WHERE owner_id IS NOT NULL ORDER BY name")
        ]
    return result


@router.post("/packages", status_code=status.HTTP_201_CREATED)
def create_package(body: PackageBody, request: Request, principal: ManagerPrincipal, db: Db):
    limits = [getattr(body.limits, k) for k in LIMITS]
    try:
        cur = db.execute(
            "INSERT INTO packages (name, owner_id, max_websites, max_databases, max_mailboxes,"
            " max_users, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (body.name.strip(), _package_owner(principal), *limits, int(time.time())),
        )
    except sqlite3.IntegrityError as exc:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, "there's already a package with this name"
        ) from exc
    _audit(db, request, principal, "package.create", body.name)
    return accounts.package_public(accounts.package_row(db, cur.lastrowid))


def _own_package(db: sqlite3.Connection, principal: Principal, package_id: int) -> sqlite3.Row:
    row = accounts.package_row(db, package_id)
    if row is None or row["owner_id"] != _package_owner(principal):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "no such package")
    return row


@router.patch("/packages/{package_id}")
def update_package(
    package_id: int, body: PackageUpdate, request: Request, principal: ManagerPrincipal, db: Db
):
    row = _own_package(db, principal, package_id)
    name = body.name.strip() if body.name else row["name"]
    limits = (
        [getattr(body.limits, k) for k in LIMITS]
        if body.limits
        else [row[f"max_{k}"] for k in LIMITS]
    )
    try:
        db.execute(
            "UPDATE packages SET name = ?, max_websites = ?, max_databases = ?, max_mailboxes = ?,"
            " max_users = ? WHERE id = ?",
            (name, *limits, package_id),
        )
    except sqlite3.IntegrityError as exc:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, "there's already a package with this name"
        ) from exc
    _audit(db, request, principal, "package.update", name)
    return accounts.package_public(accounts.package_row(db, package_id))


@router.delete("/packages/{package_id}")
def delete_package(package_id: int, request: Request, principal: ManagerPrincipal, db: Db):
    row = _own_package(db, principal, package_id)
    n = db.execute("SELECT COUNT(*) FROM users WHERE package_id = ?", (package_id,)).fetchone()[0]
    if n:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            f"{n} accounts use this package; give them another one first",
        )
    db.execute("DELETE FROM packages WHERE id = ?", (package_id,))
    _audit(db, request, principal, "package.delete", row["name"])
    return {"id": package_id}


# ---------------------------------------------------------------------------
# Your own account
# ---------------------------------------------------------------------------


@router.get("/account")
def my_account(principal: CurrentPrincipal, db: Db, agent: Agent):
    account = accounts.get_account(db, principal.user.id)
    assert account is not None
    row = db.execute("SELECT email FROM users WHERE id = ?", (account.id,)).fetchone()
    data = {"user": principal.user.public(), "email": row["email"]}
    if account.role != "admin":
        data.update(accounts.summary(db, agent, account))
    return data


@router.post("/account/password")
def change_password(body: PasswordBody, request: Request, principal: CurrentPrincipal, db: Db):
    if principal.impersonator_id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "not while signed in as someone else")
    if not auth.verify_password(db, principal.user.id, body.current_password):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "your current password is wrong")
    try:
        auth.set_password(db, principal.user.username, body.new_password)
    except auth.AuthError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    _audit(db, request, principal, "account.password", principal.user.username)
    return {"ok": True, "signed_out": True}
