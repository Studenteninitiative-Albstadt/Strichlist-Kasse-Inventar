# app: analytics

## Zweck

Read-only Aggregation/Reporting. Kein eigener mutabler Zustand — liest über `audit`, `inventory`,
`bar`, `members` und stellt Kennzahlen bereit.

## Aktueller Stand

- Keine Modelle. `services.py` als Platzhalter für Aggregations-Funktionen.

## Roadmap

- `revenue_by_date()`, `member_tally_history(member)`, `stock_burndown(item)`, `event_review(event)`.
- Endpoints für: kleine Member-Grafen (Preis/Datum/Anzahl) und volle Admin-Analysen.
- Caching schwerer Queries.
