"""Run the Tela panel and agent locally with simulated system services.

Nothing on this machine is changed: the web server, MariaDB, mail and backup
tools are the fakes from tests/fakes.py, and all state goes to a temporary
folder. Used by tools/capture_readme.py for the README screenshots.

    .venv/bin/python tools/devserver.py STATE_DIR [PORT]
"""

from __future__ import annotations

import os
import sys
import threading
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(REPO / "src"), str(REPO)]


def main() -> None:
    state = Path(sys.argv[1]).resolve()
    port = int(sys.argv[2]) if len(sys.argv) > 2 else 8090
    (state / "lsws/conf").mkdir(parents=True, exist_ok=True)

    from tests.conftest import STOCK_HTTPD, running_agent

    httpd = state / "lsws/conf/httpd_config.conf"
    if not httpd.exists():
        httpd.write_text(STOCK_HTTPD)
    dirs = {
        "TELA_OLS_ROOT": "lsws",
        "TELA_SITES_ROOT": "home",
        "TELA_STATE_DIR": "sites",
        "TELA_LETSENCRYPT_DIR": "letsencrypt",
        "TELA_CONFIG": "none.conf",
        "TELA_PMA_ROOT": "pma",
        "TELA_PMA_TOKENS": "pma-tokens",
        "TELA_PDNS_DIR": "pdns",
        "TELA_MAILHOST_ROOT": "mailhost",
        "TELA_WEBMAIL_ROOT": "webmail",
        "TELA_BACKUP_STAGING": "backup-staging",
        "TELA_PANEL_DATA": "panel-data",
        "TELA_SUSPENDED_ROOT": "suspended",
    }
    for key, sub in dirs.items():
        os.environ[key] = str(state / sub)

    from tests.fakes import (
        FakeBackupHost,
        FakeCloudflare,
        FakeMailSystem,
        FakeMariaDB,
        FakePowerDNS,
        FakeSystem,
    )

    from tela_agent import backups, sysops
    from tela_agent.actions import backups as backup_actions
    from tela_agent.actions import databases, dns, mail

    fake = FakeSystem()
    fake.letsencrypt = state / "letsencrypt"
    fake.sites_root = state / "home"
    sysops.system = fake
    db = FakeMariaDB()
    databases.server = lambda paths: db
    dns.cloudflare_client = FakeCloudflare()
    dns.powerdns = lambda paths: FakePowerDNS(state / "pdns")
    mail_system = FakeMailSystem(state / "mail")
    mail.system = lambda: mail_system
    host = FakeBackupHost(db)
    backups.host = lambda: host
    backups.mariadb_server = lambda paths: db
    backup_actions.launch = lambda paths, job: threading.Thread(
        target=backups.execute, args=(paths, job), daemon=True
    ).start()

    import uvicorn

    from tela import auth
    from tela.app import create_app
    from tela.config import Config
    from tela.db import connect, migrate

    socket = state / "agent.sock"
    with running_agent(socket, {os.getuid()}):
        config = Config(data_dir=state / "data", agent_socket=socket, web_dir=REPO / "web")
        migrate(config.db_path)
        conn = connect(config.db_path)
        if not conn.execute("SELECT 1 FROM users WHERE username = 'admin'").fetchone():
            auth.create_user(conn, "admin", "dev-admin-password-123", "admin")
        conn.close()
        uvicorn.run(create_app(config), host="127.0.0.1", port=port, log_level="warning")


if __name__ == "__main__":
    main()
