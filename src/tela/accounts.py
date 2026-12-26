"""Who may manage whose things, hosting packages, and their limits.

Administrators manage everything. A reseller manages their own things and their
clients' (users whose parent is the reseller). A user manages only their own.

A package limits how many websites, databases and mailboxes an account may have
(no value = no limit). For a reseller the package counts the reseller's own
things plus all their clients', and also limits how many clients they may have.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from typing import Any

from fastapi import HTTPException, status

from .agent_client import AgentClient
from .api.common import call_agent

LIMITS = ("websites", "databases", "mailboxes", "users")
NOUNS = {
    "websites": ("website", "websites"),
    "databases": ("database", "databases"),
    "mailboxes": ("mailbox", "mailboxes"),
    "users": ("client account", "client accounts"),
}


@dataclass(frozen=True)
class Account:
    id: int
    username: str
    role: str
    parent_id: int | None
    package_id: int | None
    disabled: bool


def get_account(db: sqlite3.Connection, user_id: int) -> Account | None:
    row = db.execute(
        "SELECT id, username, role, parent_id, package_id, disabled FROM users WHERE id = ?",
        (user_id,),
    ).fetchone()
    if row is None:
        return None
    return Account(row["id"], row["username"], row["role"], row["parent_id"], row["package_id"],
                   bool(row["disabled"]))  # fmt: skip


def scope(db: sqlite3.Connection, user_id: int, role: str) -> set[int] | None:
    """The user ids whose things this user may manage; None means everyone's."""
    if role == "admin":
        return None
    ids = {user_id}
    if role == "reseller":
        ids |= {r["id"] for r in db.execute("SELECT id FROM users WHERE parent_id = ?", (user_id,))}
    return ids


def clients(db: sqlite3.Connection, reseller_id: int) -> set[int]:
    return {r["id"] for r in db.execute("SELECT id FROM users WHERE parent_id = ?", (reseller_id,))}


# ---------------------------------------------------------------------------
# Packages
# ---------------------------------------------------------------------------


def package_row(db: sqlite3.Connection, package_id: int | None) -> sqlite3.Row | None:
    if package_id is None:
        return None
    return db.execute("SELECT * FROM packages WHERE id = ?", (package_id,)).fetchone()


def package_public(row: sqlite3.Row, users: int | None = None) -> dict[str, Any]:
    data = {
        "id": row["id"],
        "name": row["name"],
        "owner_id": row["owner_id"],
        "limits": {k: row[f"max_{k}"] for k in LIMITS},
    }
    if users is not None:
        data["users"] = users
    return data


def packages_for(db: sqlite3.Connection, owner_id: int | None) -> list[sqlite3.Row]:
    """Packages an administrator (owner_id None) or a reseller has made."""
    if owner_id is None:
        sql, args = "SELECT * FROM packages WHERE owner_id IS NULL ORDER BY name", ()
    else:
        sql, args = "SELECT * FROM packages WHERE owner_id = ? ORDER BY name", (owner_id,)
    return db.execute(sql, args).fetchall()


# ---------------------------------------------------------------------------
# Usage and limits
# ---------------------------------------------------------------------------


def own_counts(db: sqlite3.Connection, agent: AgentClient) -> dict[int, dict[str, int]]:
    """Per user: the websites, databases, mailboxes and client accounts they own
    themselves (a reseller's clients' things are counted for the clients)."""
    counts: dict[int, dict[str, int]] = {}

    def bump(user_id: int | None, kind: str, n: int = 1) -> None:
        if user_id is None:
            return
        entry = counts.setdefault(user_id, dict.fromkeys(LIMITS, 0))
        entry[kind] += n

    site_owner = {
        r["domain"]: r["owner_id"] for r in db.execute("SELECT domain, owner_id FROM websites")
    }
    for owner in site_owner.values():
        bump(owner, "websites")
    for row in db.execute("SELECT parent_id FROM users WHERE parent_id IS NOT NULL"):
        bump(row["parent_id"], "users")
    if site_owner:
        for site in call_agent(agent, "website.list"):
            bump(site_owner.get(site["domain"]), "databases", len(site.get("databases", [])))
    mail_owner = {
        r["domain"]: r["owner_id"] for r in db.execute("SELECT domain, owner_id FROM mail_domains")
    }
    if mail_owner:
        try:
            listing = call_agent(agent, "mail.domain.list")
        except HTTPException:  # no mail server: no mailboxes
            listing = []
        for domain in listing:
            bump(mail_owner.get(domain["domain"]), "mailboxes", domain["mailboxes"])
    return counts


def total(counts: dict[int, dict[str, int]], user_ids: set[int]) -> dict[str, int]:
    result = dict.fromkeys(LIMITS, 0)
    for user_id in user_ids:
        for kind, n in counts.get(user_id, {}).items():
            result[kind] += n
    return result


def usage(db: sqlite3.Connection, agent: AgentClient, user_ids: set[int]) -> dict[str, int]:
    """How many websites, databases, mailboxes and client accounts these users have."""
    return total(own_counts(db, agent), user_ids)


def _accounts_charged(db: sqlite3.Connection, owner: Account) -> list[tuple[Account, set[int]]]:
    """Each account whose package a new thing of `owner` counts against, with the
    users whose things count toward that package."""
    charged = []
    if owner.role == "reseller":
        charged.append((owner, {owner.id} | clients(db, owner.id)))
    elif owner.role == "user":
        charged.append((owner, {owner.id}))
    if owner.parent_id is not None:
        parent = get_account(db, owner.parent_id)
        if parent is not None:
            charged.append((parent, {parent.id} | clients(db, parent.id)))
    return charged


def check_limit(db: sqlite3.Connection, agent: AgentClient, owner_id: int, kind: str,
                adding: int = 1) -> None:  # fmt: skip
    """Refuse (403) if `adding` more of `kind` would go over a package's limit."""
    owner = get_account(db, owner_id)
    if owner is None or owner.role == "admin":
        return
    for account, ids in _accounts_charged(db, owner):
        package = package_row(db, account.package_id)
        limit = package[f"max_{kind}"] if package is not None else None
        if limit is None:
            continue
        used = usage(db, agent, ids)[kind]
        if used + adding > limit:
            noun = NOUNS[kind][0 if limit == 1 else 1]
            if account.id == owner_id:
                who = f"The package of {account.username}"
            else:
                who = f"The reseller package of {account.username}"
            raise HTTPException(
                status.HTTP_403_FORBIDDEN,
                f"{who} allows {limit} {noun} and they're all in use"
                if used >= limit
                else f"{who} allows {limit} {noun}; this would make {used + adding}",
            )


def summary(db: sqlite3.Connection, agent: AgentClient, account: Account) -> dict[str, Any]:
    """An account's package and what it uses of it."""
    ids = {account.id} | (clients(db, account.id) if account.role == "reseller" else set())
    package = package_row(db, account.package_id)
    return {
        "package": package_public(package) if package is not None else None,
        "usage": usage(db, agent, ids),
    }
