# app: bar

## Zweck

Das eigentliche POS / der Bar-Betrieb am Abend. Bar-Personal tippt Getränke als Kacheln, die Kasse
summiert auf, zieht vom Inventar ab — alles namentlich und lückenlos auditiert.

## Aktueller Stand (Stubs)

- `Order` — Bestellung mit `staff` (namentliche Zuordnung), `state`, `submitted_at`, **`edit_deadline`**
  (serverseitiges ~30-Sek-Fenster), optionalem `event`, `total`. UUID-PK.
- `OrderLine` — Position: `product` **oder** Wildcard (`is_wildcard` + `label` + manueller Preis), bzw.
  Longdrink über `spirit` + `mixer`; `unit_price`-Snapshot + `line_total`.

## Roadmap

- Kachel-POS (Kategorien, Bilder), Warenkorb mit Live-Summe, Undo/Korrektur während der Bestellung.
- Submit → schreibt `audit.AuditEvent` + `inventory.StockMovement` (Service, keine direkte Mutation).
- 30-Sek-Edit-Fenster serverseitig über `edit_deadline` (Server-Uhr); Edits bevorzugt als Korrektur-Lines.
- Longdrink-Auswahl: erst Spirituose, dann Softdrink.

## Gotchas

- Edit-Fenster **niemals** der Client-Uhr vertrauen — `submitted_at` + `edit_deadline` serverseitig prüfen.
- Preise als Snapshot auf der Line speichern, damit spätere Preisänderungen alte Bestellungen nicht verändern.
