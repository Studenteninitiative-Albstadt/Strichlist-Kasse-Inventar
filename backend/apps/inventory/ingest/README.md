# inventory.ingest — Rechnungs-Import (implementiert für Text-PDFs)

Ablauf (umgesetzt):

1. PDF hochladen → `SupplierInvoice` wird angelegt.
2. `parser.parse_invoice_pdf()` extrahiert via **pdfplumber** Header (Lieferant, Beleg-Nr, Datum) und die
   Positionstabelle (spalten-positionsbasiert), klassifiziert Zeilen (stock/fee/meta/free) und stoppt vor
   der Leergut-/Pfand-Sektion. → `InvoiceLine`s (nur `stock` ist standardmäßig `include`).
3. **Review** (Admin-UI): Positionen prüfen/korrigieren — übernehmen ja/nein, Menge, EK, Zuordnung zu
   `StockItem` (oder neu anlegen).
4. **Confirm** → positive `StockMovement`s (reason=purchase) + `StockItem.last_ek_price`-Update + `AuditEvent`,
   alles in **einer** Transaktion.

## Parser-Hinweise / Grenzen

- Nur **Text-PDFs** (kein OCR). Gescannte/fotografierte Rechnungen → später `pytesseract` + `pdf2image`.
- Nur **einseitige** Positionstabellen (v1). Mehrseitig: Fortsetzungslogik nötig.
- Spaltenerkennung über Header-x-Positionen; bei sehr anderen Lieferanten-Layouts kann das Review nachjustieren.
- Getestet gegen `beispiel-rechnung/Rechnung526720__15_04_2026.pdf` (Tillinger KG).
- EK je Lagereinheit = `Gesamtpreis / Menge` (z. B. Kiste→Flasche); im Review überschreibbar.
