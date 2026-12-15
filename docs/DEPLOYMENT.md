# Marto deployment guide

Written for: the operator (sysadmin/developer) deploying Marto to a single Linux server. All hostnames, users and paths are placeholders (`<...>`).

Architecture: one Nginx serves the built frontend and reverse-proxies `/api/` to a **single** uvicorn process. The browser only ever talks to one origin (`https://<domain>`), because the API sends **no CORS headers** and the refresh cookie must be same-site.

## 1. Backend

```bash
# Python >= 3.15 as declared in pyproject.toml, and uv
cd /srv/marto/marto-api
uv sync --no-dev
cp .env.example .env && chmod 600 .env     # then edit; see below
uv run alembic upgrade head                # create/upgrade the schema (never create_all)
uv run python -m app.scripts.create_admin  # one-off interactive admin bootstrap
```

`.env` (production; see `.env.example` for every variable): `DEBUG=false`, `DATABASE_URL=sqlite+aiosqlite:////srv/marto/data/marto.db` (absolute path, outside the code tree), `JWT_SECRET_KEY=<python -c "import secrets;print(secrets.token_urlsafe(64))">`. With `DEBUG=false` the app refuses to start if the secret is under 32 characters or contains "change". `DEBUG=false` also turns on the `Secure` flag of the refresh cookie, so HTTPS is mandatory.

Start (one worker only, see section 6):

```bash
uv run uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1 --proxy-headers --forwarded-allow-ips 127.0.0.1
```

Media: set `MEDIA_ROOT=/srv/marto/media` (absolute path, writable by the service user) to keep uploads outside the code tree; if unset it defaults to `<marto-api>/media`. Back it up and keep it on persistent disk. With `DEBUG=false` the app refuses to start when `MEDIA_ROOT` is not writable or the SQLite directory does not exist.

Startup validation (`DEBUG=false`): the app exits immediately with a clear message if `JWT_SECRET_KEY` is short or a placeholder, `JWT_ALGORITHM` is not HS256/384/512, `MEDIA_ROOT` is relative, `LOG_LEVEL` is invalid, or a rate-limit value is below 1.

### systemd (`/etc/systemd/system/marto-api.service`)

```ini
[Unit]
Description=Marto API
After=network.target

[Service]
User=<service-user>
WorkingDirectory=/srv/marto/marto-api
ExecStart=/srv/marto/marto-api/.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1 --proxy-headers --forwarded-allow-ips 127.0.0.1
Restart=on-failure
RestartSec=3
NoNewPrivileges=true
ReadWritePaths=/srv/marto

[Install]
WantedBy=multi-user.target
```

`systemctl daemon-reload && systemctl enable --now marto-api`

## 2. Frontend

```bash
cd /srv/marto/marto-web
npm ci
echo "VITE_API_BASE_URL=/api" > .env.production     # same-origin; no secrets belong here
npm run build                                       # output: dist/
rsync -a --delete dist/ /var/www/marto/
```

All `VITE_*` values are public once built. The access token lives in memory only; the refresh token is an HttpOnly cookie. Nothing auth-related is in localStorage.

## 3. Nginx + HTTPS

```nginx
# http {} context: rate-limit zones (per client IP)
limit_req_zone $binary_remote_addr zone=marto_login:10m    rate=5r/m;
limit_req_zone $binary_remote_addr zone=marto_register:10m rate=3r/m;
limit_req_status 429;

server {
    listen 80;
    server_name <domain>;
    return 301 https://$host$request_uri;
}

server {
    listen 443 ssl;
    http2 on;
    server_name <domain>;
    ssl_certificate     /etc/letsencrypt/live/<domain>/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/<domain>/privkey.pem;

    client_max_body_size 1m;                 # default for every API call; image uploads get more below
    add_header Strict-Transport-Security "max-age=31536000" always;
    add_header X-Content-Type-Options nosniff always;
    add_header X-Frame-Options DENY always;
    add_header Referrer-Policy strict-origin-when-cross-origin always;

    root /var/www/marto;
    index index.html;

    # SPA routing: browser refresh on /orders/12 etc. must serve index.html
    location / { try_files $uri /index.html; }
    location /assets/ { expires 1y; add_header Cache-Control "public, immutable"; }

    # Do not expose API docs publicly
    location ~ ^/api/(docs|redoc|openapi\.json) { return 404; }

    # Rate-limited endpoints. Exact-match locations must repeat the proxy settings.
    # Login: 5 req/min sustained, burst of 5 extra (about 10 attempts in the first minute).
    location = /api/auth/login {
        limit_req zone=marto_login burst=5 nodelay;
        proxy_pass http://127.0.0.1:8000/auth/login;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_cookie_path /auth /api/auth;
    }
    # Registration (POST /user): 3 req/min sustained, burst of 4.
    location = /api/user {
        limit_req zone=marto_register burst=4 nodelay;
        proxy_pass http://127.0.0.1:8000/user;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    # Image uploads: the API accepts up to 15 MB per image (utils/storage.py MAX_IMAGE_SIZE).
    # Nginx limits the WHOLE request body and one request can carry several images
    # (product: 5, seller gallery: 10, domain: 10), so allow 10 x 15 MB plus multipart overhead.
    # Without this, Nginx answers 413 before the API sees a file that is within the limit.
    location ~ ^/api/(sellers/me/(logo|images)|products/[0-9]+/images|domains/[0-9]+/images)$ {
        client_max_body_size 160m;
        proxy_request_buffering on;          # Nginx buffers the body; uvicorn never sees a slow upload
        proxy_pass http://127.0.0.1:8000/$1;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    location /api/ {
        proxy_pass http://127.0.0.1:8000/;   # trailing slash strips /api
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        # API sets the cookie with Path=/auth; the browser reaches it at /api/auth
        proxy_cookie_path /auth /api/auth;
    }
}
```

Certificates: `certbot --nginx -d <domain>` (or your CA of choice), with auto-renewal enabled. `proxy_cookie_path` is the production equivalent of the Vite dev proxy's `cookiePathRewrite`; without it login works but silent refresh does not.

### Rate limiting (two layers)

1. **Nginx (first line)**: the `limit_req` rules above apply to `POST /api/auth/login` and `POST /api/user`; excess requests get HTTP 429 before reaching Python.
2. **Application (backstop, no extra dependency)**: an in-process sliding window per client IP counts every attempt on `POST /auth/login` and `POST /user` and answers 429 with a `Retry-After` header. Defaults (env, see `.env.example`): login 10 per 60 s, registration 10 per 600 s; `RATE_LIMIT_ENABLED=false` turns it off if Nginx alone is preferred.

The app limiter keys on the client IP that uvicorn reports, so `--proxy-headers --forwarded-allow-ips 127.0.0.1` (already in the start command) is required behind Nginx; without it every user shares the proxy's IP and would be limited together. State is per process and resets on restart, which is correct for the supported single worker. Users behind one shared NAT (office, campus) share a limit: raise the numbers if that is your audience.

## 4. Health checks and restart

- `GET /api/health` liveness (always 200 if the process is up).
- `GET /api/health/db` readiness (503 if the DB cannot answer `SELECT 1`).

Restart/deploy: take a backup (section 5) → `git pull` → `uv sync --no-dev` → `uv run alembic upgrade head` → `systemctl restart marto-api` → build and rsync the frontend → check both health URLs. Rollback: restore the previous code and, if a migration ran, the pre-deploy backup.

## 5. Database and media backup

Never copy a live `.db` file with `cp`. Use SQLite's online backup API (works while the API runs):

```bash
#!/bin/sh
# /usr/local/bin/marto-backup.sh  (run nightly from cron/systemd timer)
set -eu
D=/srv/marto; B=/srv/backups/marto; T=$(date +%Y%m%d-%H%M%S)
mkdir -p "$B"
python3 - "$D/data/marto.db" "$B/marto-$T.db" <<'PY'
import sqlite3, sys
src = sqlite3.connect(sys.argv[1]); dst = sqlite3.connect(sys.argv[2])
src.backup(dst); 
ok = dst.execute("PRAGMA integrity_check").fetchone()[0]
dst.close(); src.close()
sys.exit(0 if ok == "ok" else 1)
PY
tar -czf "$B/media-$T.tar.gz" -C "$D/marto-api" media
find "$B" -name 'marto-*.db' -mtime +14 -delete
find "$B" -name 'media-*.tar.gz' -mtime +14 -delete
```

Retention suggestion: 14 daily local copies plus a weekly/monthly copy off the server. A backup that was never restored is not a backup: test the restore quarterly.

Restore: `systemctl stop marto-api` → keep the broken file aside → copy the chosen `marto-<ts>.db` to `data/marto.db` → extract the matching media archive → `PRAGMA integrity_check` → `alembic current` (must match `alembic heads`) → `systemctl start marto-api` → `/api/health/db`.

## 6. SQLite caveats

- Run exactly **one** uvicorn worker. The app sets `foreign_keys=ON` and `busy_timeout=5000`, but not WAL mode. Several workers or heavy parallel writes raise "database is locked" (surfaced as HTTP 503).
- Everything (users, orders, stock) is on one file on one disk: no replication and no point-in-time recovery beyond the last backup.
- See the PostgreSQL trade-off in the release report; migration is a deliberate decision, not part of this guide.

## 7. Logging and monitoring

The app writes structured JSON lines (one object per line) to stdout; systemd keeps them in the journal (`journalctl -u marto-api -o cat | jq`). Level is `LOG_LEVEL` (default INFO). Events, logger `marto.*`:

| Event | Level | Meaning |
|---|---|---|
| `app.startup` / `app.shutdown` | INFO | process lifecycle |
| `app.startup_failed` | CRITICAL | production environment check failed |
| `api.error` | WARNING | response 401/403/429 or 5xx (method, path, status, client IP only) |
| `api.unhandled_exception`, `db.error` | ERROR | unexpected exception; the client gets a generic 500 |
| `db.health_check_failed` | ERROR | `/health/db` could not reach the database |
| `rate_limit.exceeded` | WARNING | a client hit the limiter |
| `upload.rejected` / `upload.storage_failed` | WARNING / ERROR | image refused (reason code) or disk write failed |

Nothing logged contains passwords, tokens, cookies, Authorization headers, request bodies or email addresses; exceptions are logged by type only, and SQL bound parameters are hidden from SQL logs and errors. Caveat: with `DEBUG=true` SQLAlchemy still echoes SQL text (without parameters): keep `DEBUG=false` in production. Minimum viable monitoring:

- External uptime probe on `/api/health/db` (every minute, alert after 2 failures).
- Alert on disk usage > 80% for the data and media volumes.
- Alert when the newest file in `/srv/backups/marto` is older than 26 hours.
- Alert on bursts of `api.error` with `path=/auth/login` and `status=401`/`429` (credential stuffing), any `db.error` or `db.health_check_failed`, and any `status>=500`.
- Never log request bodies, `Authorization` headers or the `refresh_token` cookie.
- Make sure Nginx's access log is rotated (logrotate).

## 8. Seller onboarding

Registration is open: the register page lets a person choose Buy or Sell and calls `POST /user` with role `BUYER` or `SELLER`; there is no approval step. A new seller signs in, lands on `/seller`, and is sent to `/seller/profile` to create the storefront profile. Because anyone can become a seller, rely on the rate limits above and review new sellers (`sellers` table) periodically.
