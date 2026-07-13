# SIA — Strichliste · Kasse · Inventar

Internes, web-basiertes Tool der **Studenteninitiative Albstadt (SIA)** zur Ablösung der händischen
Strichliste: ein **POS** (Bar-Kasse am Abend), eine **digitale Strichliste** für Mitglieder und eine
**Inventarisierung** (perspektivisch inkl. Einscannen von Lieferanten-Rechnungen). Alles hinter Login,
alles auditierbar.

> **Stand:** Phasen 0–5 der Roadmap sind umgesetzt (Auth inkl. 2FA + vertraute Geräte, Bar-POS,
> Strichliste mit 4-Augen-Bezahlen, Inventar, Rechnungs-Parser mit OCR, Analysen, Audit).
> Offen: SumUp (optional) und Hardening-Punkte. Siehe `docs/roadmap.md`.
>
> ⚠️ `python manage.py seed_demo` legt Demo-Nutzer mit bekannten Passwörtern an — **nur für
> die lokale Entwicklung**, niemals auf einem erreichbaren Server ausführen.

## Stack

| Schicht   | Technologie |
|-----------|-------------|
| Frontend  | Vue 3 + Vite + TypeScript + Bootstrap 5 (SCSS), Pinia, Vue Router |
| Backend   | Django 5.2 LTS + Django REST Framework, django-otp |
| Datenbank | PostgreSQL 17 |
| Betrieb   | Docker + docker-compose, nginx (Reverse Proxy / TLS in Prod) |

## Quickstart (Entwicklung)

```bash
cp .env.example .env          # Werte bei Bedarf anpassen
docker compose up --build     # db + backend (migriert) + frontend (Vite)
```

Danach:

- Frontend (SPA): <http://localhost:5173>
- Django-Admin:   <http://localhost:8000/admin/>
- Health-Check:   <http://localhost:8000/api/health/>

Superuser anlegen:

```bash
docker compose exec backend python manage.py createsuperuser
```

Bequemer geht's über den `Makefile`-Wrapper: `make up`, `make superuser`, `make migrate`, `make logs`, `make down`.

## Architektur in einem Satz

Eine Vue-SPA spricht per Session-Cookie (httpOnly) + CSRF mit einer modularen Django/DRF-API; jede
Geld- oder Bestandsbewegung wird als **append-only Ledger-Eintrag** verbucht und **lückenlos auditiert**.
Details in [`docs/`](docs/).

## Repo-Layout

```
backend/    Django-Projekt (config/) + modulare Apps (apps/)
frontend/   Vue-3-SPA (modular nach Rollen: bar / member / admin)
nginx/      Reverse-Proxy-Konfiguration für Prod
docs/       Architektur-, Auth-, Audit-, Security- & Roadmap-Doku
Vereinlogos/ Original-SVG-Logos (Quelle; ins Frontend kopiert)
```

Jeder größere Ordner hat eine eigene `README.md` mit Zweck, Stand und Roadmap.
