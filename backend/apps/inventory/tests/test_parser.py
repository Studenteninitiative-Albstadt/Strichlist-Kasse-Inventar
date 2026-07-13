"""Parser v2 tests — pinned against the real sample invoice in the repo.

The sample (Tillinger KG) covers the hard cases: multi-word descriptions that
bleed into the Gebinde column, wrapped meta rows, free/fee/meta classification
and crate-vs-unit quantities.
"""

from pathlib import Path

import pytest

from apps.inventory.ingest.matcher import match_stock_item
from apps.inventory.ingest.parser import _num, parse_invoice_pdf

SAMPLE = (
    Path(__file__).resolve().parents[4]
    / "beispiel-rechnung"
    / "Rechnung526720__15_04_2026.pdf"
)

pytestmark = pytest.mark.skipif(
    not SAMPLE.exists(), reason="Beispiel-Rechnung nicht im Repo"
)


@pytest.fixture(scope="module")
def parsed():
    with open(SAMPLE, "rb") as fh:
        return parse_invoice_pdf(fh)


def test_header_fields(parsed):
    assert parsed.invoice_number == "526720"
    assert str(parsed.invoice_date) == "2026-04-15"
    assert parsed.supplier_name.startswith("Tillinger")
    assert parsed.table_found is True
    assert parsed.ocr_used is False


def test_stock_lines_have_correct_quantities_and_prices(parsed):
    # NB: "Hirsch Helles" appears twice (purchase + free crate) — pick the stock one.
    hirsch = next(
        ln
        for ln in parsed.lines
        if ln.raw_description == "Hirsch Helles" and ln.kind == "stock"
    )
    assert hirsch.quantity == 140  # 7 Kisten × 20 Flaschen
    assert hirsch.menge == 7
    assert hirsch.line_total == 117.60
    assert not hirsch.flags

    by_desc = {ln.raw_description: ln for ln in parsed.lines}
    vodka = by_desc["9 Mile Vodka"]
    assert vodka.quantity == 2
    assert vodka.unit_price == 15.50
    assert vodka.line_total == 31.00


def test_description_bleed_is_repaired(parsed):
    """'Bad Dürrheimer Mineralwasser classic' once lost words to Gebinde."""
    line = next(ln for ln in parsed.lines if "Bad Dürrheimer" in ln.raw_description)
    assert line.raw_description == "Bad Dürrheimer Mineralwasser classic"
    assert line.gebinde == "20 x 0,500"
    assert line.quantity == 20


def test_meta_rows_stay_separate(parsed):
    gratis = [ln for ln in parsed.lines if ln.raw_description.lower().startswith("gratis")]
    assert len(gratis) == 1
    assert gratis[0].kind == "meta"
    salitos = next(ln for ln in parsed.lines if "Salitos" in ln.raw_description)
    assert salitos.raw_description == "Salitos Ice"


def test_free_and_fee_classification(parsed):
    frees = [ln for ln in parsed.lines if ln.kind == "free"]
    assert len(frees) == 1 and frees[0].quantity == 100

    fees = {ln.raw_description for ln in parsed.lines if ln.kind == "fee"}
    assert "Handlingspauschale" in fees
    assert any("Logistikzuschlag" in f for f in fees)


def test_sum_mismatch_is_flagged(parsed):
    """Maut: 178 × 0,02 ≠ 3,74 (gerundeter Literpreis) -> review flag."""
    maut = next(ln for ln in parsed.lines if "Maut" in ln.raw_description)
    assert "sum_mismatch" in maut.flags


def test_num_german_formats():
    assert _num("1.234,56") == 1234.56
    assert _num("16,80") == 16.80
    assert _num("5") == 5
    assert _num("12,50-") == -12.50  # SAP-style trailing minus (Leergut)
    assert _num("") is None
    assert _num("abc") is None


def test_matcher_maps_invoice_names_to_stock_items():
    class Item:
        def __init__(self, name):
            self.name = name
            self.product = None

    items = [Item("Hirsch Helles 0,33"), Item("Fritz-Kola"), Item("Jägermeister 1l")]
    assert match_stock_item("Hirsch Helles", items).name == "Hirsch Helles 0,33"
    assert match_stock_item("Fritz Kola", items).name == "Fritz-Kola"
    assert match_stock_item("Völlig Unbekanntes Getränk XY", items) is None


def test_scanned_pdf_degrades_gracefully(tmp_path, monkeypatch):
    """Image-only PDF without a working tesseract -> no lines, but warnings."""
    import pypdfium2 as pdfium

    doc = pdfium.PdfDocument(str(SAMPLE))
    images = [doc[i].render(scale=1.5).to_pil() for i in range(len(doc))]
    doc.close()
    scan = tmp_path / "scan.pdf"
    images[0].save(scan, save_all=True, append_images=images[1:])

    import apps.inventory.ingest.parser as parser_mod

    monkeypatch.setattr(parser_mod, "_ocr_page_words", lambda f, i: None)
    with open(scan, "rb") as fh:
        inv = parse_invoice_pdf(fh)
    assert inv.lines == []
    assert inv.warnings  # user-visible explanation instead of silent emptiness


def test_ocr_words_flow_through_the_same_pipeline(monkeypatch):
    """Fake OCR output must produce parsed lines like a text PDF would."""
    import pypdfium2 as pdfium
    import io

    doc = pdfium.PdfDocument(str(SAMPLE))
    img = doc[0].render(scale=1.5).to_pil()
    doc.close()
    buf = io.BytesIO()
    img.save(buf, format="pdf")
    buf.seek(0)

    fake_rows = [
        # header
        [("Artikelbezeichnung", 20), ("Gebinde", 150), ("Menge", 230), ("Einzelpreis", 300), ("Gesamtpreis", 380)],
        # one stock line
        [("Testbier", 20), ("20", 150), ("x", 170), ("0,5", 180), ("2", 235), ("10,00", 305), ("20,00", 385)],
    ]

    def fake_ocr(fileobj, page_index):
        words = []
        for row_idx, row in enumerate(fake_rows):
            for text, x in row:
                words.append(
                    {"text": text, "x0": x, "x1": x + 8 * len(text), "top": 100 + row_idx * 20, "bottom": 110 + row_idx * 20}
                )
        return words

    import apps.inventory.ingest.parser as parser_mod

    monkeypatch.setattr(parser_mod, "_ocr_page_words", fake_ocr)
    inv = parse_invoice_pdf(buf)
    assert inv.ocr_used is True
    assert inv.table_found is True
    line = next(ln for ln in inv.lines if ln.raw_description == "Testbier")
    assert line.quantity == 2
    assert line.unit_price == 10.0
    assert line.line_total == 20.0
