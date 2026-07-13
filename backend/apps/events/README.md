# app: events

## Zweck

Veranstaltungen/Abende: Getränke je Event gruppieren und auswerten, wie ein Abend lief.

## Aktueller Stand (Stubs)

- `Event` — Name, Datum, `state` (planned/active/closed), Notiz.
- `EventDrinkGroup` — Produktgruppe je Event (M2M zu `catalog.Product`), Basis für Event-spezifische
  Angebote/Specials.

## Roadmap

- Aktiven Abend setzen; Orders/Striche/Bewegungen automatisch dem aktiven Event zuordnen.
- Event-spezifische Preise/Specials.
- Abend-Review (mit `analytics`).
