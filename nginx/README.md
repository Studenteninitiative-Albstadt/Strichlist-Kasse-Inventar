# nginx — Reverse Proxy (Produktion)

## Zweck

In Produktion ist nginx der einzige öffentlich erreichbare Dienst. Er

- serviert die gebaute Vue-SPA (statische Assets, History-Mode-Fallback auf `index.html`),
- proxyt `/api/` und `/admin/` an das Django-Backend (gunicorn),
- serviert Djangos `collectstatic`-Output unter `/static/`,
- terminiert TLS (Zertifikate aus `certs/`),
- setzt Security-Header und **rate-limitet die Auth-Endpoints** (`/api/auth/`) gegen Brute-Force.

## Aktueller Stand

- `nginx.conf` — vollständige Prod-Konfiguration (HTTP). TLS-Block als auskommentiertes Template enthalten.
- `proxy_headers.conf` — gemeinsame Proxy-Header (`Host`, `X-Forwarded-*`).
- `certs/` — leer (git-ignored); hier `fullchain.pem` + `privkey.pem` ablegen.

nginx läuft **nur im Prod-Stack** (`docker-compose.prod.yml`). In der Entwicklung spricht der Browser
direkt mit dem Vite-Dev-Server (`:5173`), der `/api` an das Backend proxyt — kein nginx nötig.

## Roadmap / Gotchas

- TLS aktivieren: Zertifikate nach `certs/`, 443-`server`-Block einkommentieren, HSTS-Header aktivieren,
  HTTP→HTTPS-Redirect setzen.
- **CSP** ist bewusst streng (`script-src 'self'`). Wird das Frontend um externe Quellen (Fonts, CDNs)
  erweitert, muss die Policy nachgezogen werden.
- Optionales **IP-Allowlist / VPN**: per `allow`/`deny` im `server`-Block oder vorgelagerter Firewall —
  siehe `docs/security.md`.
- Upload-Limit (`client_max_body_size 25m`) ist bereits für die spätere Rechnungs-PDF-Funktion großzügig gesetzt.
