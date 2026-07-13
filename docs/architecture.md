# Architektur

## Überblick

```
            ┌──────────────────────── Browser (Tablet/Laptop) ────────────────────────┐
            │                         Vue 3 SPA (Bootstrap)                            │
            └───────────────┬───────────────────────────────────────┬─────────────────┘
                            │  Dev: Vite-Dev-Server (:5173)          │  Prod: nginx (:443)
                            │  proxyt /api → backend                 │  serviert SPA, proxyt /api + /admin
                            ▼                                        ▼
                   ┌─────────────────────────── Django + DRF (gunicorn) ───────────────┐
                   │  config/ (settings, urls)                                          │
                   │  apps/  core · accounts · members · catalog · bar · inventory      │
                   │         payments · audit · events · analytics                      │
                   └───────────────┬───────────────────────────────────────────────────┘
                                   ▼
                            PostgreSQL 17
```

## Komponenten

- **SPA (frontend/):** modular nach Rollen (`modules/bar|member|admin`), Pinia-State, rollen-geschütztes
  Routing, zentraler API-Client (axios + CSRF).
- **API (backend/):** Django 5.2 + DRF, eine App je Geschäftsdomäne. Session-Auth (httpOnly-Cookie).
- **DB:** PostgreSQL überall (Dev + Prod) für Parität.
- **Reverse Proxy (nginx, Prod):** TLS, Security-Header, Auth-Rate-Limit, SPA-Auslieferung.

## Request-Fluss (Beispiel: Strich hinzufügen, Zielbild)

1. Mitglied tippt „Bier 1 €" in der SPA → `POST /api/members/tally/`.
2. DRF-View validiert, ruft Service: legt `members.TallyEntry` an, bucht `inventory.StockMovement`
   (−1) und schreibt `audit.AuditEvent` — in **einer** DB-Transaktion.
3. Antwort aktualisiert den Member-Store; kleine Analyse-Grafen lesen aus `analytics`.

## Querschnitts-Prinzip

Domain-Apps mutieren keine Salden/Zähler direkt. Geld- und Bestandsänderungen entstehen ausschließlich
als **Bewegungen** (`inventory`) und **Events** (`audit`) über Services. Das macht Korrekturen,
Audit und die spätere Rechnungs-OCR sauber. Details: [audit-and-ledger.md](audit-and-ledger.md).

## Modularität

- Neue Backend-Domäne = neue App unter `apps/` + Eintrag in `LOCAL_APPS` (siehe `backend/README.md`).
- Neuer Frontend-Bereich = Ordner unter `src/modules/` + Route (siehe `frontend/README.md`).
