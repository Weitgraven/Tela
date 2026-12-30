"""Builds README.md and its pictures in docs/readme/.

Change the README here, not in README.md. Facts (version, PHP versions, ports,
supported Ubuntu releases, installer options, number of tests) are read from the
repo; screenshots come from tools/capture_readme.py.

    .venv/bin/python tools/make_readme.py      # needs Pillow
    python3 tools/check_readme.py
"""

from __future__ import annotations

import re
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from readme_kit import Kit  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SHOTS = ROOT / "docs/readme/captures"

# Tela's own colours (web/style.css) and font (web/vendor/fonts).
LINEN, WARP, INDIGO, INDIGO_SOFT = "#edf0f2", "#ffffff", "#23306b", "#3a4a96"
THREAD, TEXT, MUTED, MADDER, WELD = "#c9d0da", "#1c2340", "#5a6380", "#b8323f", "#3f7d4e"
WEFT = "#c9d0f2"  # the light threads of the logo


# ---------------------------------------------------------------------------
# Facts from the repo
# ---------------------------------------------------------------------------


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf8")


INSTALL = read("install.sh")
VERSION = re.search(r'__version__ = "([^"]+)"', read("src/tela/__init__.py")).group(1)
PHP_VERSIONS = re.search(r'TELA_PHP_VERSIONS:-([^}"]+)', INSTALL).group(1).split()
PMA_PORT = re.search(r"TELA_PMA_PORT:-(\d+)", INSTALL).group(1)
PANEL_PORT = re.search(r'^TELA_PORT="(\d+)"', INSTALL, re.M).group(1)
UBUNTU = (
    re.search(r'SUPPORTED_UBUNTU="([^"]+)"', read("install/steps/10-preflight.sh")).group(1).split()
)
OPTIONS = re.findall(r"^  (--[a-z-]+(?: [A-Z]+)?)\s{2,}(.+)$", INSTALL, re.M)
PHP_RANGE = f"{PHP_VERSIONS[0]}–{PHP_VERSIONS[-1]}"


def count_tests() -> int | None:
    try:
        out = subprocess.run(
            [sys.executable, "-m", "pytest", "--collect-only", "-q"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=300,
        ).stdout
    except (OSError, subprocess.TimeoutExpired):
        return None
    match = re.search(r"(\d+) tests? collected", out)
    return int(match.group(1)) if match else None


TESTS = count_tests()

# The roadmap: the source for what's done (strike-through in the old README).
MILESTONES = [
    ("Installer, login, server dashboard", True),
    ("Websites: virtual hosts, PHP versions, Let's Encrypt SSL", True),
    ("Databases: MariaDB databases and users, phpMyAdmin with single sign-on", True),
    ("DNS: Cloudflare and PowerDNS, automatic records for websites", True),
    ("Email: Postfix, Dovecot, Rspamd, DKIM/SPF/DMARC, webmail", True),
    ("Backups: restic to S3, Backblaze B2 or SFTP, scheduled, with restore", True),
    ("WordPress: install, staging, cloning, updates", True),
    ("Users: client accounts, hosting packages, resellers", True),
    ("Firewall and Fail2ban management, two-factor authentication", False),
]
DONE = sum(done for _, done in MILESTONES)

# What has been run where. Update when something is tried on a real server.
TESTED = [
    ("Websites and Let's Encrypt SSL", "yes", "yes"),
    ("Databases and phpMyAdmin sign-on", "yes", "yes"),
    ("DNS: Cloudflare and Tela DNS", "yes", "not yet"),
    ("Email: sending, receiving, webmail", "yes", "yes"),
    ("Backups and restore", "yes, with real restic", "not yet"),
    ("WordPress install and editor", "yes, with real WP-CLI and MariaDB", "yes"),
    ("WordPress staging, push and copy", "yes, with real WP-CLI and MariaDB", "not yet"),
    ("Users, packages, resellers", "yes", "not yet"),
]

# ---------------------------------------------------------------------------
# Pictures
# ---------------------------------------------------------------------------

kit = Kit(
    out="docs/readme",
    paper=WARP,
    ink=TEXT,
    edge=THREAD,
    accent=INDIGO,
    soft=MUTED,
    font="Instrument Sans,Segoe UI,Helvetica Neue,Arial,sans-serif",
    font_files=[
        str(ROOT / "web/vendor/fonts/instrument-sans-latin-standard-normal.woff2"),
        "DejaVuSans.ttf",
    ],
)
TMP = Path(tempfile.mkdtemp())


def crop(name: str, box: tuple[int, int, int, int]) -> str:
    """Part of a screenshot (left, top, right, bottom), as a temporary file."""
    im = Image.open(SHOTS / f"{name}.png").convert("RGB").crop(box)
    path = TMP / f"{name}-{'-'.join(map(str, box))}.png"
    im.save(path)
    return str(path)


MAIN = (250, 20, 950, 420)  # the top of a page, without the menu


def weave(x: float, y: float, size: float, ground: str = INDIGO, thread: str = WEFT) -> str:
    """Tela's logo: three warp threads crossed by two weft threads."""
    s = size / 32
    r = f'<rect x="{x}" y="{y}" width="{size}" height="{size}" rx="{7 * s:.1f}" fill="{ground}"/>'
    lines = "".join(
        f'<line x1="{x + vx * s:.1f}" y1="{y + 8 * s:.1f}" x2="{x + vx * s:.1f}" y2="{y + 24 * s:.1f}" opacity=".55"/>'
        for vx in (9, 16, 23)
    ) + "".join(
        f'<line x1="{x + 7 * s:.1f}" y1="{y + hy * s:.1f}" x2="{x + 25 * s:.1f}" y2="{y + hy * s:.1f}"/>'
        for hy in (12, 20)
    )
    return r + f'<g stroke="{thread}" stroke-width="{3 * s:.1f}" stroke-linecap="round">{lines}</g>'


def threads(
    x: float, y: float, w: float, h: float, step: int = 14, colour: str = INDIGO_SOFT
) -> str:
    """A woven field: faint warp lines and stronger weft lines."""
    warp = "".join(
        f'<line x1="{x + i:.0f}" y1="{y}" x2="{x + i:.0f}" y2="{y + h}"/>'
        for i in range(step // 2, int(w), step)
    )
    weft = "".join(
        f'<line x1="{x}" y1="{y + j:.0f}" x2="{x + w}" y2="{y + j:.0f}"/>'
        for j in range(step // 2, int(h), step * 2)
    )
    return (
        f'<g stroke="{colour}" stroke-width="2" opacity=".35">{warp}</g>'
        f'<g stroke="{colour}" stroke-width="2" opacity=".7">{weft}</g>'
    )


def hero() -> None:
    title_box = kit.rect(0, 0, 440, 520, INDIGO) + threads(0, 0, 440, 520)
    body = (
        title_box
        + weave(56, 70, 72, WARP, INDIGO)
        + kit.text(56, 250, "Tela", 96, WARP, bold=True)
        + kit.para(
            58, 306, "A free web hosting control panel for your own server.", 330, 26, "#dfe4f7"
        )
        + kit.text(58, 450, f"Version {VERSION} · Ubuntu {' and '.join(UBUNTU)}", 19, WEFT)
        + kit.photo(crop("websites", (236, 0, 1280, 666)), 470, 40, 690, 440)
        + f'<rect x="470" y="40" width="690" height="440" rx="10" fill="none" stroke="{THREAD}" stroke-width="2"/>'
    )
    alt = (
        f"Tela: a free web hosting control panel for your own server. Version {VERSION}, for "
        f"Ubuntu {' and '.join(UBUNTU)}. Next to it, the Websites page of the panel."
    )
    kit.save("hero", 1200, 520, kit.rect(0, 0, 1200, 520, LINEN) + body, alt, r=16)


def button(name: str, label: str) -> None:
    deco = kit.rect(0, 0, 76, 76, INDIGO) + weave(18, 18, 40, INDIGO, WEFT)
    kit.button(name, label, deco=deco)


def head(name: str, label: str) -> None:
    deco = (
        kit.rect(0, 0, 92, 92, INDIGO) + threads(0, 0, 92, 92, 12) + weave(24, 24, 44, WARP, INDIGO)
    )
    body = deco + kit.text(124, 61, label, 40, bold=True)
    kit.save(name, 1200, 92, body, label, 10)


def screenshot(name: str, picture: str, box: tuple[int, int, int, int], alt: str) -> None:
    left, top, right, bottom = box
    h = int(1200 * (bottom - top) / (right - left))
    kit.save(name, 1200, h, kit.photo(crop(picture, box), 0, 0, 1200, h, scale=1.2), alt)


def status_banner() -> None:
    on_server = [area for area, _, server in TESTED if server == "yes"]
    not_yet = [area for area, _, server in TESTED if server != "yes"]
    items = [
        (
            "Early development",
            f"{DONE} of {len(MILESTONES)} milestones are done. Don't run it on a "
            "production server yet.",
        ),
        ("Tried on a real server", f"On Ubuntu {UBUNTU[-1]}: " + "; ".join(on_server) + "."),
        ("Not yet on a server", "; ".join(not_yet) + ". These pass the automated tests."),
    ]
    kit.columns("status", items)


def cards() -> list[str]:
    spec = [
        (
            "card_websites",
            "websites",
            MAIN,
            "Websites",
            f"Own Linux user and PHP version ({PHP_RANGE}) per site, extra domains and free Let's "
            "Encrypt certificates.",
        ),
        (
            "card_databases",
            "databases",
            MAIN,
            "Databases",
            "MariaDB databases with their own user, and phpMyAdmin that opens without a password.",
        ),
        (
            "card_dns",
            "dns",
            MAIN,
            "DNS",
            "Records in Cloudflare or on Tela's own DNS server; new websites get their records.",
        ),
        (
            "card_email",
            "email",
            (250, 60, 950, 460),
            "Email",
            "Mailboxes, forwarders and catch-alls, spam filtering, DKIM, SPF, DMARC and webmail.",
        ),
        (
            "card_backups",
            "backups",
            MAIN,
            "Backups",
            "Encrypted backups to S3, Backblaze B2, SFTP or a disk, on a schedule, with restore.",
        ),
        (
            "card_wordpress",
            "wordpress",
            MAIN,
            "WordPress",
            "Install, update, make a staging copy and push it live, or copy a site to a new domain.",
        ),
        (
            "card_users",
            "users",
            MAIN,
            "Users and packages",
            "Client and reseller accounts, packages with limits, suspend and sign in as a client.",
        ),
        (
            "card_client",
            "client",
            MAIN,
            "For your clients",
            "Clients see only their own things and how much of their package they use.",
        ),
    ]
    rows = [spec[i : i + 3] for i in range(0, len(spec), 3)]
    names = []
    for row in rows:
        height = max(300 + len(kit.wrap(desc, 21, 352)) * 29 for *_, desc in row)
        for name, picture, box, title, desc in row:
            kit.card(name, crop(picture, box), title, desc, h=int(height))
            names.append(name)
    return names


def diagram() -> None:
    """How a request travels: browser, panel, agent, system services."""
    boxes = [
        (30, "Your browser", "HTTPS, port " + PANEL_PORT, WARP),
        (330, "tela-panel", "user \u201ctela\u201d, sandboxed", WARP),
        (630, "tela-agent", "root, fixed list of actions", WARP),
    ]
    body = kit.rect(0, 0, 1200, 300, LINEN)
    for x, title, sub, fill in boxes:
        body += kit.rect(x, 60, 220, 110, THREAD, 12) + kit.rect(x + 2, 62, 216, 106, fill, 11)
        body += kit.text(x + 110, 108, title, 26, TEXT, bold=True, mid=True)
        body += kit.text(x + 110, 140, sub, 16, MUTED, mid=True, max_w=200)
    arrows = [(250, 330, "Web"), (550, 630, "Unix socket")]
    for x1, x2, label in arrows:
        body += (
            f'<line x1="{x1 + 4}" y1="115" x2="{x2 - 12}" y2="115" stroke="{INDIGO}" stroke-width="3"/>'
            f'<path d="M{x2 - 4} 115 l-12 -7 v14 z" fill="{INDIGO}"/>'
        )
        body += kit.text((x1 + x2) / 2, 100, label, 15, MUTED, mid=True)
    body += f'<line x1="854" y1="115" x2="898" y2="115" stroke="{INDIGO}" stroke-width="3"/>'
    body += f'<path d="M906 115 l-12 -7 v14 z" fill="{INDIGO}"/>'
    services = ["OpenLiteSpeed", "MariaDB", "Postfix, Dovecot", "Certbot", "restic, WP-CLI"]
    for i, svc in enumerate(services):
        y = 34 + i * 46
        body += kit.rect(910, y, 250, 38, INDIGO, 8) + kit.text(
            1035, y + 25, svc, 17, WARP, mid=True
        )
    body += kit.para(
        40,
        222,
        "The panel can't change the system itself. It asks the agent, which "
        "checks who is calling and only runs named actions that validate their "
        "own input. A bug in the web-facing code can't hand out root access.",
        820,
        19,
    )
    alt = (
        "Your browser talks HTTPS to tela-panel, which runs as the user tela in a sandbox. The panel "
        "asks tela-agent over a Unix socket; the agent runs as root with a fixed list of actions and "
        "manages OpenLiteSpeed, MariaDB, Postfix and Dovecot, Certbot, restic and WP-CLI. The panel "
        "can't change the system itself, so a bug in the web-facing code can't hand out root access."
    )
    kit.save("diagram", 1200, 300, body, alt)


def roadmap() -> None:
    body = ""
    for i, (label, done) in enumerate(MILESTONES):
        x, y = 40, 52 + i * 48
        mark = kit.rect(x, y - 22, 30, 30, INDIGO if done else LINEN, 7) + (
            f'<path d="M{x + 8} {y - 7} l6 6 l10 -12" stroke="{WARP}" stroke-width="3" fill="none"'
            f' stroke-linecap="round"/>'
            if done
            else f'<rect x="{x + 1}" y="{y - 21}" width="28" height="28" rx="6" fill="none" '
            f'stroke="{INDIGO}" stroke-width="2"/>'
        )
        body += mark + kit.text(
            x + 46, y, f"{i + 1}. {label}", 21, TEXT if done else MUTED, max_w=1080
        )
    h = 30 + len(MILESTONES) * 48
    alt = "Roadmap. " + " ".join(
        f"{i + 1}. {label}: {'done' if done else 'planned'}."
        for i, (label, done) in enumerate(MILESTONES)
    )
    kit.save("roadmap", 1200, h, body, alt)


def footer() -> None:
    body = (
        kit.rect(0, 0, 1200, 120, INDIGO)
        + threads(0, 0, 1200, 120)
        + weave(40, 28, 64, WARP, INDIGO)
        + kit.text(128, 60, "Tela", 34, WARP, bold=True)
        + kit.text(
            128,
            92,
            "Free software under the GPL 3.0. Every feature is free; there is no paid tier.",
            19,
            "#dfe4f7",
        )
    )
    kit.save(
        "footer",
        1200,
        120,
        body,
        "Tela. Free software under the GPL 3.0. Every feature is free; there is no paid tier.",
    )


# ---------------------------------------------------------------------------
# Text
# ---------------------------------------------------------------------------

NAV = [
    ("btn_install", "Install it", "#install"),
    ("btn_features", "What you get", "#features"),
    ("btn_status", "What works now", "#status"),
    ("btn_how", "How it works", "#how"),
    ("btn_roadmap", "Roadmap", "#roadmap"),
    ("btn_dev", "Development", "#development"),
]

FEATURE_DETAILS = """
<details>
<summary><b>Websites</b></summary>

Add a website under **Websites** in the panel. Each website gets:

- its own Linux user, so PHP from one site can't read another site's files;
- a home folder `/home/<domain>/` with `public_html/` for your files and
  `logs/` for its access and error logs;
- its own PHP version, switchable at any time;
- extra domain names (www is added automatically);
- a free Let's Encrypt certificate once the domain's DNS points at the server,
  and an optional redirect of all visitors to HTTPS.

Tela owns the web server configuration it generates:
`/usr/local/lsws/conf/tela/` and `/usr/local/lsws/conf/vhosts/<domain>/`.
These files are rebuilt on every change, so don't edit them by hand; use
`.htaccess` in `public_html` for per-site rules instead. Tela notices a changed
`.htaccess` within 30 seconds and reloads the web server. If the web server
fails to start after a change, Tela restores the previous configuration.

</details>

<details>
<summary><b>Databases and phpMyAdmin</b></summary>

Add a database under **Databases** and pick the website it belongs to. Its name
is prefixed with the website's system user (`shop_wordpress`), and a MariaDB user
with the same name gets full rights on that database only. The password is shown
once; Tela doesn't store it, but you can set a new one at any time. Deleting a
website also deletes its databases.

**phpMyAdmin** opens from the database list without asking for a password.
Behind the button, Tela creates a temporary MariaDB user that can only see that
website's databases, and hands its credentials to phpMyAdmin through a link
that works once, within a minute. Temporary users are removed after 12 hours.
phpMyAdmin can't be signed into any other way. It runs on port {pma} (set
`TELA_PMA_PORT` when installing to change it), uses the panel's certificate and
runs PHP as its own `tela-pma` user.

</details>

<details>
<summary><b>DNS</b></summary>

Tela manages DNS records in one of two places, chosen per domain:

- **Cloudflare**: for domains that use Cloudflare's nameservers. Add an API
  token with "Zone: Read" and "DNS: Edit" permissions under **DNS → Settings**,
  then add a zone by picking it from your Cloudflare account. Records stay in
  Cloudflare; Tela edits them through the API, including the proxy (orange
  cloud) setting. Removing the zone from Tela leaves it untouched in Cloudflare.
- **Tela DNS**: Tela's own authoritative DNS server (PowerDNS), installed with
  `--with-dns-server`. Set your nameserver names (e.g. `ns1.example.com` and
  `ns2.example.com`) under **DNS → Settings**, register them with their IP at
  your registrar, and point your domains at them. Port 53 (TCP and UDP) must be
  reachable. To free port 53 the installer turns off systemd-resolved's local
  stub listener; the server itself keeps resolving names normally.

Set the server's public IP under **DNS → Settings**. New zones and new websites
then get `@` and `www` A (and AAAA) records pointing at it, unless the names
already have records. Behind a router, use the router's public IP.

</details>

<details>
<summary><b>Email</b></summary>

1. **Email → Mail server**: set the mail server's host name, e.g.
   `mail.example.com`, and give it an A record pointing at the server (not
   proxied, if you use Cloudflare). Then click **Get certificate** for a Let's
   Encrypt certificate (port 80 must be reachable), so mail apps and webmail
   don't warn.
2. **Add domain**: Tela creates a DKIM key for it. If the domain has a DNS zone
   in Tela, the MX, SPF, DKIM and DMARC records are added for you; otherwise the
   page lists them to add where your DNS is.
3. Add mailboxes (with an optional size limit) and forwarders. A forwarder
   with `*` as its address is a catch-all for addresses without a mailbox.

Mail apps connect to the host name: IMAP on 993 (SSL/TLS), SMTP on 465
(SSL/TLS) or 587 (STARTTLS), with the full address as user name. Webmail
(Roundcube) is at `https://<mail host name>/`.

Turning off sign-in for a mailbox keeps it receiving mail. Clients can add email
for their own websites' domains and manage their mailboxes; the mail server
settings are for administrators.

Things to check, especially on a home connection:

- Many internet providers block outgoing port 25. Then receiving works but
  other servers can't be reached when sending. Ask the provider to unblock it.
- Mail servers distrust home IP addresses: mail from a new server on a home
  connection can land in spam even when SPF, DKIM and DMARC pass. Set a reverse
  DNS (PTR) record for your IP to the mail host name if your provider allows it.
- Forward ports 25, 465, 587 and 993 (and 995, 143, 110 if you use POP3 or plain
  IMAP) to the server.

</details>

<details>
<summary><b>Backups</b></summary>

Under **Backups → Add destination**, choose where backups go:

- **S3-compatible storage**: Backblaze B2 (S3 endpoint), Wasabi, Cloudflare R2,
  Amazon S3, MinIO, …
- **Backblaze B2** through its own API
- **SFTP**: any server or NAS you can reach over SSH. Tela shows an SSH key to
  add to that user's `~/.ssh/authorized_keys`.
- **A local folder**, e.g. on a second disk. This doesn't protect against
  losing the server.

Each destination has its own schedule (daily, weekly or by hand), retention
(how many daily, weekly and monthly backups to keep) and selection: website
files, databases, email and the server configuration. Every run makes one
snapshot per website (its files without `logs/`, a dump of each of its
databases, and its mail) plus one of the server configuration (`/etc/tela`,
certificates, mail and DNS settings, the panel database).

Backups are encrypted with a password Tela generates and shows once; **Show
password** shows it again. Keep it somewhere safe: if the server is lost, it's
the only way to read the backups. To use the backups from a new server, add the
same destination there and enter the password under "Connect to an existing
backup repository".

**Restore a website** lists a site's backups from every destination and
restores its files (all, or one file or folder), its databases and its mail.
Restoring files replaces the site's files with the backed-up ones; restoring
mail brings back deleted messages and keeps newer ones. A site's owner can
back up and restore their own sites. Failed backups can send an email.

The server configuration snapshot isn't restored from the panel. To get files
out of it by hand:

```bash
export RESTIC_REPOSITORY='<location shown in the panel>' RESTIC_PASSWORD='<password>'
restic snapshots --tag server
restic restore latest --tag server --target /root/restore
```

</details>

<details>
<summary><b>WordPress</b></summary>

The **WordPress** page lists every website and whether WordPress runs on it.

- **Install WordPress** on an empty website: Tela creates a database, downloads
  WordPress in the language you pick, and sets up the admin account with the
  password shown in the form (Tela doesn't keep it). Pretty permalinks are on.
- **Manage** shows the WordPress version, plugins and themes, and what can be
  updated. **Update everything** updates WordPress itself, all plugins and all
  themes.
- **Make a staging copy** copies the site, files and database, to
  `staging.<domain>` with its addresses changed, and asks search engines not
  to index it. Give that name a DNS record (Tela adds it when the domain's DNS
  is in Tela). When you're happy with the changes, **Push to live** copies the
  staging site's files and/or database back over the live site. Before that,
  Tela saves the live site as it was in `.tela/before-push` in the site's home
  (root only).
- **Copy to another website** clones a site to another, empty website.
  Administrators can type a new domain and the website is created.

WP-CLI runs as the website's own user with the website's PHP version. For your
own use there's the `wp` command, e.g.
`sudo -u <site user> wp --path=/home/<domain>/public_html plugin list`.

Behind Cloudflare, set the domain's SSL/TLS mode to **Full (strict)** once the
site has a certificate. With **Off** or **Flexible**, saving in the block
editor fails with "not a valid JSON response".

</details>

<details>
<summary><b>Users, packages and resellers</b></summary>

There are three kinds of accounts:

- **Administrators** manage the whole server.
- **Clients** see and manage only their own websites, databases, email, DNS
  zones and WordPress sites, and add websites themselves.
- **Resellers** have clients of their own: they add client accounts, make
  their own packages and manage their clients' things.

**Users → Packages** sets how many websites, databases and mailboxes an
account may have (an empty field means no limit). A reseller's package also
limits their number of client accounts, and counts the reseller's own things
together with all of their clients'. Resellers give their clients one of their
own packages.

Under **Users → Accounts** you add accounts (Tela makes the password and shows
it once), change their package, give them a new password, and:

- **Suspend**: the account can't sign in and its websites show a "suspended"
  page instead of the site. Suspending a reseller suspends its clients too.
  Email keeps working.
- **Sign in as**: see the panel exactly as that client does. A bar at the top
  takes you back to your own account.
- **Delete**: only for an account that has nothing left; delete or move its
  websites (Websites → a site → Owner), mail domains and DNS zones first.

Everyone can change their own password under **Account** (click your name at
the bottom of the menu), and clients see their package's use on the
dashboard. Disk space isn't limited yet, and only administrators add DNS zones.

</details>
"""

SECURITY = """
<details>
<summary><b>Security in detail</b></summary>

The panel runs as the unprivileged `tela` user inside a systemd sandbox and
cannot change the system itself. Anything that needs root (a new site, a
mailbox, a certificate) is requested from the agent over
`/run/tela/agent.sock`. The agent:

- only accepts connections from root and the `tela` user, checked with the
  peer credentials of the socket;
- only runs actions that are registered by name in `src/tela_agent/actions/`,
  each validating its own parameters;
- never runs shell strings.

Long tasks (backups, restores, WordPress copies) run as separate jobs in their
own systemd unit, so the panel never waits on them.

Other security defaults:

- Passwords are hashed with Argon2id.
- Session cookies are `HttpOnly`, `Secure` and `SameSite=Strict`.
- Every state-changing request needs a CSRF token.
- Failed logins are throttled per IP and per username.
- The panel sends a strict Content-Security-Policy and loads nothing from
  third parties.
- The OpenLiteSpeed WebAdmin console only listens on 127.0.0.1.

</details>
"""

DEVELOPMENT = """
<details>
<summary><b>Run the tests and the panel locally</b></summary>

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
.venv/bin/pytest            # tests, including a real agent on a temp socket
.venv/bin/ruff check .      # lint
shellcheck -x install.sh install/lib.sh install/steps/*.sh
```

To click around in the panel without installing anything system-wide, start it
with simulated system services (the fakes from the tests) and a temporary state
folder:

```bash
.venv/bin/python tools/devserver.py /tmp/tela-dev    # http://127.0.0.1:8090
```

Sign in as `admin` with the password `dev-admin-password-123`. Nothing on your
machine changes: no web server, database or mail server is touched.

The frontend has no build step: edit `web/app.js`, `web/js/*.js` and
`web/style.css` and reload.

</details>

<details>
<summary><b>The <code>tela</code> command</b></summary>

```bash
sudo tela user list
sudo tela user add jan --role user --generate     # roles: admin, reseller, user
sudo tela user passwd admin                       # also signs out existing sessions
sudo tela status                                  # server status as JSON
sudo tela version
```

</details>

<details>
<summary><b>Repository layout</b></summary>

```
install.sh              entry point; fetches the code and runs install/steps/*
install/lib.sh          installer helpers
install/steps/          one file per install step, run in order
systemd/                service units (installed with @TELA_DIR@ filled in)
src/tela/               panel: FastAPI app, accounts, SQLite, CLI
src/tela_agent/         agent: socket server and privileged actions
web/                    frontend: Vue 3 with no build step, self-hosted fonts
tests/                  pytest suite
tools/                  README generator, screenshots, local dev server
docs/readme/            pictures for this README (generated)
```

</details>

<details>
<summary><b>Change this README</b></summary>

README.md and the pictures in `docs/readme/` are generated. Change the text in
`tools/make_readme.py`, then:

```bash
python3 tools/capture_readme.py          # new screenshots (Playwright)
.venv/bin/python tools/make_readme.py    # README.md and docs/readme/*.svg
python3 tools/check_readme.py            # links, pictures and alt text
```

The screenshots come from the panel running with `tools/devserver.py` and
example data that `tools/capture_readme.py` puts in through the panel's API.

</details>

<details>
<summary><b>License and credits</b></summary>

Tela is licensed under the [GNU General Public License v3.0](LICENSE).
Bundled third-party files: Vue (MIT) and Instrument Sans (SIL Open Font
License, see `web/vendor/fonts/OFL.txt`).

Tela is an independent project inspired by CyberPanel's feature set. It
shares no code with CyberPanel and is not affiliated with it.

</details>
"""


def install_section() -> str:
    options = "\n".join(f"| `{opt}` | {desc.strip()} |" for opt, desc in OPTIONS if opt != "-h")
    php = ", ".join(PHP_VERSIONS[:-1]) + f" and {PHP_VERSIONS[-1]}"
    return f"""
On a fresh **Ubuntu {" or ".join(UBUNTU)}** server (2 GB memory or more), as root:

```bash
curl -sSL https://raw.githubusercontent.com/Weitgraven/Tela/main/install.sh | sudo bash
```

When it finishes, the installer prints the panel address (port {PANEL_PORT}) and the
admin password. The panel uses a self-signed certificate at first, so your
browser warns on the first visit. The credentials are also saved in
`/root/tela-credentials.txt`, readable by root only.

To upgrade, run the same command again. Your sites, databases, accounts,
configuration and credentials are left alone.

<details>
<summary><b>Installer options</b></summary>

```bash
curl -sSL https://raw.githubusercontent.com/Weitgraven/Tela/main/install.sh \\
  | sudo bash -s -- --hostname server1.example.com --port {PANEL_PORT} --php 8.3
```

| Option | |
| --- | --- |
{options}

PHP {php} are installed so each website can choose its own. Set
`TELA_PHP_VERSIONS` to install a different set.

</details>

<details>
<summary><b>What gets installed</b></summary>

| Component | Purpose |
| --- | --- |
| OpenLiteSpeed + LSPHP {PHP_RANGE} | Web server and PHP |
| Certbot | Free Let's Encrypt certificates, renewed automatically |
| MariaDB | Databases (local connections only) |
| phpMyAdmin | Database management, single sign-on from the panel, port {PMA_PORT} |
| Postfix | Sending and receiving mail (25, submission on 587 and 465) |
| Dovecot | Mailboxes over IMAP (993, 143) and POP3 (995, 110) |
| Rspamd + Redis | Spam filtering and DKIM signing |
| Roundcube | Webmail on the mail server's host name |
| WP-CLI | WordPress installs, updates, staging and copies; also as `wp` |
| restic | Encrypted, deduplicated backups, checked every 15 minutes by `tela-backup.timer` |
| Tela panel | Web interface, `tela-panel` service, port {PANEL_PORT} |
| Tela agent | Privileged helper, `tela-agent` service, Unix socket only |

With `--with-dns-server`: PowerDNS as an authoritative DNS server.

</details>
"""


def status_section() -> str:
    rows = "\n".join(f"| {area} | {tests} | {server} |" for area, tests, server in TESTED)
    tests = f"{TESTS} automated tests" if TESTS else "the automated tests"
    return f"""
<details>
<summary><b>What has been tried where</b></summary>

"Automated tests" means the {tests} in `tests/`, which run on every push. "Real
server" means a fresh Ubuntu {UBUNTU[-1]} server installed with `install.sh`.
Ubuntu {UBUNTU[0]} is supported by the installer, but most testing was on {UBUNTU[-1]}.

| Area | Automated tests | Real server |
| --- | --- | --- |
{rows}

Known limits:

- Disk space isn't limited per account yet.
- Email from a home connection often lands in spam (see Email above).
- Firewall, Fail2ban and two-factor sign-in come in milestone {len(MILESTONES)}.

</details>
"""


def build() -> str:
    hero()
    for name, label, _ in NAV:
        button(name, label)
    heads = [
        ("head_install", "Install it"),
        ("head_features", "What you get"),
        ("head_status", "What works now"),
        ("head_how", "How it works"),
        ("head_roadmap", "Roadmap"),
        ("head_dev", "Development"),
    ]
    for name, label in heads:
        head(name, label)
    screenshot(
        "screen_email",
        "email",
        (0, 0, 1280, 800),
        "The Email page for example.com in the Tela panel: three mailboxes with their "
        "storage use and size limit, a forwarder, and buttons for a new password, a size "
        "limit, turning off sign-in and deleting.",
    )
    status_banner()
    card_names = cards()
    diagram()
    roadmap()
    footer()

    links = {name: anchor for name, _, anchor in NAV}
    return f"""<!-- Made by tools/make_readme.py. Change the text there, not here. -->

<h1 align="center">{kit.img("hero")}</h1>

<p align="center">Websites, email, DNS, databases, WordPress and backups on your own server,
managed from one panel. Every feature is free: there are no paid add-ons and no premium tier.</p>

{kit.grid([n for n, _, _ in NAV], per=3, links=links)}

{kit.img("screen_email")}

<p align="center"><sub>Screenshots: the panel running locally with <code>tools/devserver.py</code>
(simulated system services) and example data put in by <code>tools/capture_readme.py</code>.</sub></p>

{kit.img("status")}

<a id="install"></a>

{kit.img("head_install")}
{install_section()}
<a id="features"></a>

{kit.img("head_features")}

{kit.grid(card_names, per=3)}
{FEATURE_DETAILS.replace("{pma}", PMA_PORT)}
<a id="status"></a>

{kit.img("head_status")}
{status_section()}
<a id="how"></a>

{kit.img("head_how")}

{kit.img("diagram")}
{SECURITY}
<a id="roadmap"></a>

{kit.img("head_roadmap")}

{kit.img("roadmap")}

<a id="development"></a>

{kit.img("head_dev")}
{DEVELOPMENT}
{kit.img("footer")}
"""


if __name__ == "__main__":
    import os

    os.chdir(ROOT)
    page = build()
    (ROOT / "README.md").write_text(page, encoding="utf8", newline="\n")
    sizes = sum(f.stat().st_size for f in (ROOT / "docs/readme").glob("*.svg"))
    print(f"README.md written; {len(kit.alts)} pictures, {sizes / 1e6:.1f} MB")
