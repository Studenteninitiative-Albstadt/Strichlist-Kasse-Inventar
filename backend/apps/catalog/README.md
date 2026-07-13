# app: catalog

## Zweck

Stammdaten: Getränkekategorien, Produkte, Preise und „Specials". Quelle der Wahrheit dafür, *was*
verkauft werden kann und zu *welchem* Preis — ohne eigenen Geld-/Bestandszustand.

## Aktueller Stand (Stubs)

- `DrinkCategory` — Longdrink, Shot, Flaschenbier, Softdrink, Special (mit `sort_order`).
- `Product` — Name, Kategorie, **`role`** (standard / spirit / mixer), Bild, `is_special`, `is_active`.
- `Price` — Betrag + `valid_from`/`valid_to`; **append-only Preishistorie** (nie mutiert).

## Roadmap

- DRF-Endpoints: Kachel-Katalog fürs POS (gruppiert nach Kategorie, nur `is_active`).
- Longdrink-Komponentenlogik (Spirit + Mixer → aufgelöster Preis auf der Bestell-Line).
- Admin-Funktionen: Preise bearbeiten/historisieren, Specials anlegen.

## Gotchas

- **Keine Kombinatorik-Explosion**: KEIN Produkt je Spirituose×Softdrink-Paar. Komponenten bleiben
  einzelne `Product`-Zeilen (`role=spirit|mixer`); das gewählte Paar + der aufgelöste Preis landen auf
  `bar.OrderLine`.
- `Product.image` braucht Pillow (über `qrcode[pil]` installiert).
