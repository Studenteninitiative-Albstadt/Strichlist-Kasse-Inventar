# app: core

## Zweck

Gemeinsame Bausteine ohne eigene Geschäftsdomäne — die anderen Apps erben/nutzen sie, damit
Verhalten konsistent und DRY bleibt.

## Aktueller Stand

- `models.PriceTier` — die zwei Strichlisten-Preisstufen (1 € / 2 €) als `TextChoices`.
- `models.TimeStampedModel` — abstrakte Basis mit `created_at` / `updated_at`.
- `models.UUIDModel` — abstrakte Basis mit nicht-enumerierbarem UUID-Primärschlüssel (für Audit-Zeilen).
- `views.health` + `api/urls.py` — `GET /api/health/` (Liveness, ohne Auth; nutzt der Container-Healthcheck).

## Roadmap

- Gemeinsame DRF-Basisklassen (Pagination, Throttle-Scopes, `BaseAPIView`-Mixins).
- Gemeinsame Exceptions / Service-Basis.

## Gotchas

- `health` ist die einzige Pre-Login-Oberfläche der API und gibt bewusst nichts Sensibles preis.
