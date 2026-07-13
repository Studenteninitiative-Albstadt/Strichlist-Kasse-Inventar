# app: inventory

## Zweck

Bestand als **append-only Bewegungs-Ledger**. Aktueller Bestand eines Artikels = Σ der Bewegungs-Deltas.

## Aktueller Stand

- `StockItem` — Lagerartikel (optional 1:1 zu `catalog.Product`), `unit`, `sku`, `last_ek_price`.
- `StockMovement` — vorzeichenbehaftetes `delta_qty`, `reason` (sale/purchase/correction/spoilage/stocktake),
  `actor`, optional `unit_ek_price`, `occurred_at`, leichte `source_type`/`source_id`-Referenz. UUID-PK.
- `SupplierInvoice` + `InvoiceLine` — hochgeladene Lieferanten-Rechnung (PDF) + geparste Positionen mit
  Review-Status (`include`, `matched_item`, `new_item_name`, `posted`).
- `ingest/parser.py` — **implementiert** (Text-PDF via pdfplumber): parst Header + Positionstabelle.
- `api/` — Upload/Parse, Review-Edit je Position, Confirm (→ Einkaufs-Bewegungen + EK-Update + Audit),
  Bestandsliste (Σ Bewegungen) und manuelle Korrektur/Inventur.

## Roadmap

- OCR-Fallback für gescannte/fotografierte Rechnungen; mehrseitige Positionstabellen.
- Auto-Matching geparster Positionen auf bestehende `StockItem`s (Fuzzy).
- Bestands-Snapshot/Aggregat für Performance; gemeinsamer `record_movement(...)`-Service für `bar`/`members`.

## Gotchas

- **Niemals** einen mutablen `stock_qty`-Zähler einführen — Bestand ist immer die Summe der Bewegungen.
- Korrekturen = neue (kompensierende) Bewegung, nicht Editieren bestehender.
