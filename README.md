<!-- Made by tools/make_readme.py. Change the text there, not here. -->

<h1 align="center"><img src="docs/readme/hero.svg" width="100%" alt="Tela: a free web hosting control panel for your own server. Version 0.8.0, for Ubuntu 24.04 and 26.04. Next to it, the Websites page of the panel."></h1>

<p align="center">Websites, email, DNS, databases, WordPress and backups on your own server,
managed from one panel. Every feature is free: there are no paid add-ons and no premium tier.</p>

<p align="center">
  <a href="#install"><img src="docs/readme/btn_install.svg" width="32%" alt="Install it"></a>
  <a href="#features"><img src="docs/readme/btn_features.svg" width="32%" alt="What you get"></a>
  <a href="#status"><img src="docs/readme/btn_status.svg" width="32%" alt="What works now"></a>
</p>

<p align="center">
  <a href="#how"><img src="docs/readme/btn_how.svg" width="32%" alt="How it works"></a>
  <a href="#roadmap"><img src="docs/readme/btn_roadmap.svg" width="32%" alt="Roadmap"></a>
  <a href="#development"><img src="docs/readme/btn_dev.svg" width="32%" alt="Development"></a>
</p>

<img src="docs/readme/screen_email.svg" width="100%" alt="The Email page for example.com in the Tela panel: three mailboxes with their storage use and size limit, a forwarder, and buttons for a new password, a size limit, turning off sign-in and deleting.">

<p align="center"><sub>Screenshots: the panel running locally with <code>tools/devserver.py</code>
(simulated system services) and example data put in by <code>tools/capture_readme.py</code>.</sub></p>

<img src="docs/readme/status.svg" width="100%" alt="Early development: 8 of 9 milestones are done. Don&#x27;t run it on a production server yet. Tried on a real server: On Ubuntu 26.04: Websites and Let&#x27;s Encrypt SSL; Databases and phpMyAdmin sign-on; Email: sending, receiving, webmail; WordPress install and editor. Not yet on a server: DNS: Cloudflare and Tela DNS; Backups and restore; WordPress staging, push and copy; Users, packages, resellers. These pass the automated tests.">

<a id="install"></a>

<img src="docs/readme/head_install.svg" width="100%" alt="Install it">

On a fresh **Ubuntu 24.04 or 26.04** server (2 GB memory or more), as root:

```bash
curl -sSL https://raw.githubusercontent.com/Weitgraven/Tela/main/install.sh | sudo bash
```

When it finishes, the installer prints the panel address (port 8090) and the
admin password. The panel uses a self-signed certificate at first, so your
browser warns on the first visit. The credentials are also saved in
`/root/tela-credentials.txt`, readable by root only.

To upgrade, run the same command again. Your sites, databases, accounts,
configuration and credentials are left alone.

<details>
<summary><b>Installer options</b></summary>

```bash
curl -sSL https://raw.githubusercontent.com/Weitgraven/Tela/main/install.sh \
  | sudo bash -s -- --hostname server1.example.com --port 8090 --php 8.3
```

| Option | |
| --- | --- |
| `--hostname NAME` | Set the server hostname (e.g. server1.example.com) |
| `--port PORT` | Panel port (default 8090) |
| `--php VERSION` | Default PHP version (default 8.3) |
| `--branch NAME` | Git branch to install from (default main) |
| `--with-dns-server` | Also run an authoritative DNS server (PowerDNS, port 53) |

PHP 8.1, 8.2, 8.3 and 8.4 are installed so each website can choose its own. Set
`TELA_PHP_VERSIONS` to install a different set.

</details>

<details>
<summary><b>What gets installed</b></summary>

| Component | Purpose |
| --- | --- |
| OpenLiteSpeed + LSPHP 8.1–8.4 | Web server and PHP |
| Certbot | Free Let's Encrypt certificates, renewed automatically |
| MariaDB | Databases (local connections only) |
| phpMyAdmin | Database management, single sign-on from the panel, port 8091 |
| Postfix | Sending and receiving mail (25, submission on 587 and 465) |
| Dovecot | Mailboxes over IMAP (993, 143) and POP3 (995, 110) |
| Rspamd + Redis | Spam filtering and DKIM signing |
| Roundcube | Webmail on the mail server's host name |
| WP-CLI | WordPress installs, updates, staging and copies; also as `wp` |
| restic | Encrypted, deduplicated backups, checked every 15 minutes by `tela-backup.timer` |
| Tela panel | Web interface, `tela-panel` service, port 8090 |
| Tela agent | Privileged helper, `tela-agent` service, Unix socket only |

With `--with-dns-server`: PowerDNS as an authoritative DNS server.

</details>

<a id="features"></a>

<img src="docs/readme/head_features.svg" width="100%" alt="What you get">

<p align="center">
  <img src="docs/readme/card_websites.svg" width="32%" alt="Websites. Own Linux user and PHP version (8.1–8.4) per site, extra domains and free Let&#x27;s Encrypt certificates.">
  <img src="docs/readme/card_databases.svg" width="32%" alt="Databases. MariaDB databases with their own user, and phpMyAdmin that opens without a password.">
  <img src="docs/readme/card_dns.svg" width="32%" alt="DNS. Records in Cloudflare or on Tela&#x27;s own DNS server; new websites get their records.">
</p>

<p align="center">
  <img src="docs/readme/card_email.svg" width="32%" alt="Email. Mailboxes, forwarders and catch-alls, spam filtering, DKIM, SPF, DMARC and webmail.">
  <img src="docs/readme/card_backups.svg" width="32%" alt="Backups. Encrypted backups to S3, Backblaze B2, SFTP or a disk, on a schedule, with restore.">
  <img src="docs/readme/card_wordpress.svg" width="32%" alt="WordPress. Install, update, make a staging copy and push it live, or copy a site to a new domain.">
</p>

<p align="center">
  <img src="docs/readme/card_users.svg" width="32%" alt="Users and packages. Client and reseller accounts, packages with limits, suspend and sign in as a client.">
  <img src="docs/readme/card_client.svg" width="32%" alt="For your clients. Clients see only their own things and how much of their package they use.">
</p>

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
phpMyAdmin can't be signed into any other way. It runs on port 8091 (set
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

<a id="status"></a>

<img src="docs/readme/head_status.svg" width="100%" alt="What works now">

<details>
<summary><b>What has been tried where</b></summary>

"Automated tests" means the 191 automated tests in `tests/`, which run on every push. "Real
server" means a fresh Ubuntu 26.04 server installed with `install.sh`.
Ubuntu 24.04 is supported by the installer, but most testing was on 26.04.

| Area | Automated tests | Real server |
| --- | --- | --- |
| Websites and Let's Encrypt SSL | yes | yes |
| Databases and phpMyAdmin sign-on | yes | yes |
| DNS: Cloudflare and Tela DNS | yes | not yet |
| Email: sending, receiving, webmail | yes | yes |
| Backups and restore | yes, with real restic | not yet |
| WordPress install and editor | yes, with real WP-CLI and MariaDB | yes |
| WordPress staging, push and copy | yes, with real WP-CLI and MariaDB | not yet |
| Users, packages, resellers | yes | not yet |

Known limits:

- Disk space isn't limited per account yet.
- Email from a home connection often lands in spam (see Email above).
- Firewall, Fail2ban and two-factor sign-in come in milestone 9.

</details>

<a id="how"></a>

<img src="docs/readme/head_how.svg" width="100%" alt="How it works">

<img src="docs/readme/diagram.svg" width="100%" alt="Your browser talks HTTPS to tela-panel, which runs as the user tela in a sandbox. The panel asks tela-agent over a Unix socket; the agent runs as root with a fixed list of actions and manages OpenLiteSpeed, MariaDB, Postfix and Dovecot, Certbot, restic and WP-CLI. The panel can&#x27;t change the system itself, so a bug in the web-facing code can&#x27;t hand out root access.">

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

<a id="roadmap"></a>

<img src="docs/readme/head_roadmap.svg" width="100%" alt="Roadmap">

<img src="docs/readme/roadmap.svg" width="100%" alt="Roadmap. 1. Installer, login, server dashboard: done. 2. Websites: virtual hosts, PHP versions, Let&#x27;s Encrypt SSL: done. 3. Databases: MariaDB databases and users, phpMyAdmin with single sign-on: done. 4. DNS: Cloudflare and PowerDNS, automatic records for websites: done. 5. Email: Postfix, Dovecot, Rspamd, DKIM/SPF/DMARC, webmail: done. 6. Backups: restic to S3, Backblaze B2 or SFTP, scheduled, with restore: done. 7. WordPress: install, staging, cloning, updates: done. 8. Users: client accounts, hosting packages, resellers: done. 9. Firewall and Fail2ban management, two-factor authentication: planned.">

<a id="development"></a>

<img src="docs/readme/head_dev.svg" width="100%" alt="Development">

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

<img src="docs/readme/footer.svg" width="100%" alt="Tela. Free software under the GPL 3.0. Every feature is free; there is no paid tier.">
