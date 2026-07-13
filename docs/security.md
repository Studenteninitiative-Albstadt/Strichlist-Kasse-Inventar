# Sicherheit & Web-Exposure

Das Tool ist vollständig hinter Login. Wird es aus dem Web erreichbar, gelten die folgenden Maßnahmen.

## Pre-Login-Oberfläche

- Nur ein **generisches Login** ist sichtbar — keine Rollen-Hinweise, keine Benutzer-/Mitglieder-Enumeration.
- Die einzige offene API ist `GET /api/health/` (gibt nur Liveness zurück, nichts Sensibles).

## Transport & Header (nginx, Prod)

- **TLS-Terminierung** an nginx (Zertifikate in `nginx/certs/`); HTTP→HTTPS-Redirect.
- Security-Header: `Strict-Transport-Security` (HSTS), `X-Frame-Options: DENY`, `X-Content-Type-Options:
  nosniff`, `Referrer-Policy`, restriktive `Content-Security-Policy`.
- Django-seitig in Prod: `SECURE_PROXY_SSL_HEADER`, `SESSION/CSRF_COOKIE_SECURE`, HSTS-Settings.

## Auth-Härtung

- **Rate-Limiting** auf `/api/auth/` (nginx `limit_req` **und** DRF-Throttle-Scope `auth`).
- PIN-/Login-Versuche werden gezählt, gedrosselt und ins **Audit** geschrieben; Lockout bei Missbrauch.
- Passwörter/PINs gehasht (Argon2 bevorzugt); TOTP für Admin (verpflichtend) und Member-Enrollment.

## Netzwerk

- DB-Port wird in Prod **nicht** veröffentlicht (nur im internen Compose-Netz erreichbar).
- Nur nginx ist öffentlich (80/443); Backend nur intern (`expose`).
- **Optionales IP-Allowlist / VPN**: per nginx `allow/deny` im `server`-Block oder vorgelagerter Firewall,
  falls der Zugriff auf bekannte Standorte beschränkt werden soll.

## Datenminimierung & Audit

- Mitglieder werden nur vom Admin angelegt (keine Selbstregistrierung → keine offene Angriffsfläche).
- Jede sicherheitsrelevante Aktion ist auditiert (append-only, siehe [audit-and-ledger.md](audit-and-ledger.md)).

## Offene To-dos (Roadmap)

- DB-Trigger für Audit-Immutabilität, Hash-Chaining.
- Brute-Force-Schutz feinjustieren (`django-axes`), Lockout-Policy.
- Secrets-Management für Prod (kein `.env` im Image; injizierte Secrets).
