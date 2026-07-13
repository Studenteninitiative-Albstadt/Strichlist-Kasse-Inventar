# Audit & Bestands-Ledger

Zwei append-only Ledger bilden das Rückgrat: **Audit** (wer/was/wann) und **Inventory** (Bestand als
Bewegungen). Domain-Apps schreiben dort über Services hinein, statt Zähler/Salden zu mutieren.

## Audit (`apps.audit`)

- `AuditEvent`: `actor`, `action`, `entity_type`/`entity_id`, `before`/`after` (JSON), `ip_address`,
  `user_agent`, `created_at`. UUID-PK.
- **Append-only**: `save()` blockt Änderungen an bestehenden Zeilen, `delete()` wirft. (Phase-2-Härtung:
  zusätzlicher DB-Trigger; Tamper-Evidence via `prev_hash`-Chaining.)
- Einziger Schreibpfad: `audit.services.record(action=..., actor=..., entity=..., before=..., after=...)`.
  Domain-Code ruft **nie** `AuditEvent.objects.create` direkt.
- **Korrektur = neues, kompensierendes Event**, niemals ein bestehendes editieren.

## Inventory-Ledger (`apps.inventory`)

- `StockItem` (Artikel, optional 1:1 zu `catalog.Product`).
- `StockMovement`: vorzeichenbehaftetes `delta_qty`, `reason` (sale/purchase/correction/spoilage/stocktake),
  `actor`, optional `unit_ek_price`, `occurred_at`, leichte `source_type`/`source_id`-Referenz.
- **Aktueller Bestand = Σ aller Bewegungen.** Kein mutabler `stock_qty`-Zähler.
- Performance später optional über materialisierte Snapshots.

## Warum so?

- **Auditierbarkeit:** Zustand ist jederzeit aus den Bewegungen rekonstruierbar.
- **Korrekturen** sind additiv (Gegenbewegung), nichts wird überschrieben.
- **Rechnungs-OCR** (`inventory/ingest/`) fügt sich nahtlos ein: PDF → Positionen → positive
  `StockMovement`s + EK-Preisabgleich gegen `catalog.Price`.

## Transaktionen

Eine fachliche Aktion (z. B. Bar-Bestellung absenden) schreibt Order/Lines + Bewegungen + Audit in
**einer** DB-Transaktion (`transaction.atomic`). Entweder alles oder nichts.

## Beispiel

```
Bar-Bestellung „2× Bier" absenden:
  bar.Order (state=submitted, total=2.00, edit_deadline=now+30s)
  bar.OrderLine (qty=2, unit_price=1.00, line_total=2.00)
  inventory.StockMovement (item=Bier, delta=-2, reason=sale, source=bar.Order:<id>)
  audit.AuditEvent (action="bar.order.submit", actor=<staff>, after={...})
```
