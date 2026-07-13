# Backend (Django 5.2 + DRF)

Django-Projekt der SIA-App. Modular nach Geschäftsdomäne in `apps/`; das Projekt selbst (Settings, URLs,
WSGI/ASGI) liegt in `config/`.

## Aktueller Stand

Lauffähiges Skelett: alle Apps registriert, Custom-User gesetzt, `/api/health/` live, Django-Admin
erreichbar. Modelle sind **Stubs** (Felder/Relationen stehen, Business-Logik folgt).

## App-Map

| App | Verantwortung | Kernmodelle |
|---|---|---|
| `core` | Gemeinsame Basis (abstrakt) + Health | `TimeStampedModel`, `UUIDModel`, `PriceTier` |
| `accounts` | Identität, Auth, **Custom User** | `User`, `TrustedDevice` |
| `members` | Mitglieder + Strichliste | `MemberProfile`, `TallyEntry`, `PaymentRequest` |
| `catalog` | Getränke, Preise, Specials | `DrinkCategory`, `Product`, `Price` |
| `bar` | POS / Bar-Betrieb | `Order`, `OrderLine` |
| `inventory` | Bestands-Ledger (+ OCR-Seam) | `StockItem`, `StockMovement` |
| `payments` | Zahlungs-Abstraktion | `Payment` (+ `providers/`) |
| `audit` | Append-only Audit-Log | `AuditEvent` (+ `record()`) |
| `events` | Veranstaltungen | `Event`, `EventDrinkGroup` |
| `analytics` | Read-only Reports | — (services) |

**Querschnitt:** `bar`/`members`/`payments` mutieren keine Salden direkt, sondern schreiben Bewegungen
(`inventory.StockMovement`) und Events (`audit.AuditEvent`) über Services.

## Projektstruktur

```
config/settings/{base,dev,prod}.py   # env-getriebene Settings (AUTH_USER_MODEL etc.)
config/urls.py                       # /api/ + /admin/ + /api/schema|docs/
apps/<app>/                          # je App: apps.py, models.py, admin.py, api/, README.md
requirements/{base,dev,prod}.txt
entrypoint.sh                        # wait-for-db -> makemigrations -> migrate -> (prod) collectstatic
```

## Häufige Befehle (im Container)

```bash
docker compose exec backend python manage.py makemigrations
docker compose exec backend python manage.py migrate
docker compose exec backend python manage.py createsuperuser
docker compose exec backend python manage.py shell
```

## Eine neue App hinzufügen

1. `apps/<name>/` mit `apps.py` (`name = "apps.<name>"`), `models.py`, `admin.py`, `migrations/__init__.py`, `README.md`.
2. In `config/settings/base.py` unter `LOCAL_APPS` eintragen.
3. Optional `api/urls.py` anlegen und in `config/urls.py` includen.

## Gotchas

- **`AUTH_USER_MODEL` (accounts.User) muss vor der ersten Migration stehen** — ist in `base.py` gesetzt.
- `entrypoint.sh` macht im Skelett `makemigrations` beim Start (Komfort). In einem reifen Setup werden
  Migrationen committet und es läuft nur `migrate`.
