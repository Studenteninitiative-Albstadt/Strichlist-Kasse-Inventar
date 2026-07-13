"""Seam for the future supplier-invoice (PDF/OCR) ingest pipeline.

Planned flow (see README.md): upload supplier PDF -> OCR/parse line items ->
create a PurchaseBatch + positive StockMovements -> reconcile EK (purchase) prices
against catalog.Price. Kept as an empty package so the boundary is explicit and
the rest of inventory has no dependency on OCR libraries yet.
"""
