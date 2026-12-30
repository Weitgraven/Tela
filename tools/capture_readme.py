"""Screenshots of the panel for the README.

Starts tools/devserver.py (simulated system services, temporary state), fills it
with example data through the panel's own API and photographs the pages with
Playwright. The pictures go to docs/readme/captures/.

    python3 tools/capture_readme.py

Needs Playwright with Chromium; the dev server runs with .venv/bin/python when
that exists.
"""

from __future__ import annotations

import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

REPO = Path(__file__).resolve().parent.parent
OUT = REPO / "docs/readme/captures"
PORT = 8097
BASE = f"http://127.0.0.1:{PORT}"
PASSWORD = "example-client-password"
# The dev server needs Tela's dependencies; Playwright may live elsewhere.
DEV_PYTHON = (
    REPO / ".venv/bin/python" if (REPO / ".venv/bin/python").exists() else Path(sys.executable)
)


def wait_for_server() -> None:
    for _ in range(100):
        try:
            urllib.request.urlopen(BASE + "/", timeout=1)
            return
        except OSError:
            time.sleep(0.2)
    raise SystemExit("the dev server didn't start")


class Panel:
    def __init__(self, page) -> None:
        self.page = page

    def call(self, method: str, path: str, body: dict | None = None):
        result = self.page.evaluate(
            """async ([m, p, b]) => {
                const me = await (await fetch('/api/auth/me')).json();
                const r = await fetch(p, {method: m, body: b ? JSON.stringify(b) : undefined,
                  headers: {'Content-Type': 'application/json', 'X-CSRF-Token': me.csrf}});
                return {status: r.status, data: await r.json()};
            }""",
            [method, path, body],
        )
        if result["status"] >= 400:
            raise SystemExit(f"{method} {path}: {result['data']}")
        return result["data"]

    def sign_in(self, user: str, password: str) -> None:
        self.page.goto(BASE + "/")
        self.page.fill("#username", user)
        self.page.fill("#password", password)
        self.page.click("button[type=submit]")
        self.page.wait_for_selector(".sidebar")

    def shot(self, name: str, path: str, wait: str, after=None) -> None:
        self.page.goto(BASE + path)
        self.page.wait_for_selector(wait)
        if after:
            after(self.page)
        self.page.wait_for_timeout(400)
        self.page.screenshot(path=str(OUT / f"{name}.png"))
        print("captured", name)


def seed(p: Panel, state: Path) -> None:
    starter = p.call(
        "POST",
        "/api/packages",
        {"name": "Starter", "limits": {"websites": 1, "databases": 2, "mailboxes": 5}},
    )
    business = p.call(
        "POST",
        "/api/packages",
        {"name": "Business", "limits": {"websites": 5, "databases": 10, "mailboxes": 50}},
    )
    reseller = p.call(
        "POST",
        "/api/packages",
        {
            "name": "Reseller",
            "limits": {"websites": 25, "databases": 50, "mailboxes": 250, "users": 10},
        },
    )
    jan = p.call(
        "POST",
        "/api/users",
        {
            "username": "jan",
            "password": PASSWORD,
            "package_id": starter["id"],
            "email": "jan@example.net",
        },
    )
    ria = p.call(
        "POST",
        "/api/users",
        {"username": "ria", "password": PASSWORD, "role": "reseller", "package_id": reseller["id"]},
    )
    p.call(
        "POST",
        "/api/users",
        {"username": "sam", "password": PASSWORD, "package_id": business["id"]},
    )

    p.call(
        "PUT",
        "/api/dns/settings",
        {"public_ipv4": "203.0.113.10", "nameservers": ["ns1.example.com", "ns2.example.com"]},
    )
    p.call("POST", "/api/dns/zones", {"zone": "example.com", "provider": "local"})
    p.call("POST", "/api/websites", {"domain": "example.com", "php_version": "8.3"})
    p.call(
        "POST",
        "/api/websites",
        {"domain": "shop.example.org", "php_version": "8.3", "owner_id": jan["id"]},
    )
    p.call(
        "POST",
        "/api/websites",
        {"domain": "example.net", "php_version": "8.2", "owner_id": ria["id"]},
    )
    p.call("POST", "/api/databases", {"domain": "example.com", "name": "wordpress"})
    p.call("POST", "/api/databases", {"domain": "shop.example.org", "name": "shop"})

    p.call("PUT", "/api/mail/settings", {"hostname": "mail.example.com"})
    p.call("POST", "/api/mail/domains", {"domain": "example.com", "dns": True})
    for local, quota in (("info", 2048), ("sales", 1024), ("support", 0)):
        p.call(
            "POST", "/api/mail/domains/example.com/mailboxes", {"local": local, "quota_mb": quota}
        )
    p.call(
        "POST",
        "/api/mail/domains/example.com/aliases",
        {"local": "hello", "destinations": ["info@example.com"]},
    )

    dest = p.call(
        "POST",
        "/api/backups/destinations",
        {
            "name": "Second disk",
            "type": "local",
            "path": str(state / "backup-repo"),
            "schedule": {"frequency": "daily", "time": "03:00"},
        },
    )
    job = p.call("POST", f"/api/backups/destinations/{dest['id']}/run")
    for _ in range(100):
        if p.call("GET", f"/api/backups/jobs/{job['id']}")["status"] not in ("queued", "running"):
            break
        time.sleep(0.3)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        state = Path(tmp)
        server = subprocess.Popen(
            [str(DEV_PYTHON), str(REPO / "tools/devserver.py"), str(state), str(PORT)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        try:
            wait_for_server()
            with sync_playwright() as pw:
                browser = pw.chromium.launch()
                page = browser.new_page(viewport={"width": 1280, "height": 800})
                p = Panel(page)
                p.sign_in("admin", "dev-admin-password-123")
                seed(p, state)
                p.shot("websites", "/websites", ".table")
                p.shot("website", "/websites/example.com", ".panel h2")
                p.shot("databases", "/databases", ".table")
                p.shot("dns", "/dns/example.com", ".records-table")
                p.shot("email", "/email/example.com", ".mail-table")
                p.shot("backups", "/backups", ".jobs-panel")
                p.shot(
                    "wordpress",
                    "/wordpress",
                    ".table",
                    lambda pg: (
                        pg.click("text=Install WordPress >> nth=0"),
                        pg.fill("#wp-title", "Example site"),
                        pg.fill("#wp-user", "editor"),
                        pg.fill("#wp-email", "editor@example.com"),
                    ),
                )
                p.shot("users", "/users", ".users-table")
                p.shot(
                    "packages",
                    "/users",
                    ".tabs",
                    lambda pg: (
                        pg.click("[role=tab]:has-text('Packages')"),
                        pg.wait_for_selector(".table"),
                    ),
                )
                p.call("POST", "/api/auth/logout")
                p.sign_in("jan", PASSWORD)
                p.shot("client", "/", ".meters")
                browser.close()
        finally:
            server.terminate()
            server.wait()


if __name__ == "__main__":
    main()
