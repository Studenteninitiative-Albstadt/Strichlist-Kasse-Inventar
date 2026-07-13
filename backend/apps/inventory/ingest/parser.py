"""Layout-aware parser for supplier invoice PDFs — text PDFs and scans (OCR).

Every supplier formats invoices differently, so this stays a *candidate*
producer for the human review step. It must never raise on odd input.

v2 strategy
-----------
1. Extract positioned words per page — via pdfplumber for text PDFs, via
   Tesseract OCR (pypdfium2 rendering) when a page has (almost) no text layer.
   Both sources yield the same word shape: {text, x0, x1, top}.
2. Find the line-item table header by *synonyms* (Artikelbezeichnung/Artikel/
   Bezeichnung …), not by one hard-coded supplier layout. Repeated headers on
   follow-up pages continue the same table (multi-page invoices).
3. Assign words to columns by horizontal *span overlap* (robust for mixed
   left/right-aligned columns), then repair the classic failure modes:
   description words bleeding into the next column and wrapped (multi-line)
   rows.
4. Validate each row (Menge × Einzelpreis ≈ Gesamtpreis in either the crate or
   the unit reading) and attach machine-readable `flags` for the review UI
   instead of silently keeping wrong numbers.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date

import pdfplumber

# --- Row classification keywords (lowercased) ---------------------------------

FEE_KEYWORDS = (
    "handlingspauschale",
    "mautgeb",
    "maut",
    "europalette",
    "logistikzuschlag",
    "zuschlag",
    "pfand",
    "verpackung",
    "frachtkosten",
    "fracht",
    "transportkosten",
    "mindermengen",
)
META_PREFIXES = (
    "lieferschein",
    "auftrag",
    "webshop",
    "besteller",
    "gratis",
    "summen",
    "leergut",
    "übertrag",
    "uebertrag",
    "zwischensumme",
    "seite",
)
STOP_PREFIXES = ("summen", "leergut", "zwischensumme")

# --- Header synonyms -> column roles ------------------------------------------

HEADER_ROLES = {
    "desc": {
        "artikelbezeichnung",
        "artikel",
        "bezeichnung",
        "beschreibung",
        "artikelname",
        "text",
        "ware",
    },
    "gebinde": {"gebinde", "inhalt", "einheit", "geb", "verpackung", "größe", "groesse"},
    "menge": {"menge", "anzahl", "anz", "stück", "stueck", "stk", "kolli"},
    "quantity": {"gesamt"},  # total units (e.g. bottles) — Tillinger layout
    "extra": {"+fl", "fl", "pos", "artnr", "art-nr", "artikelnr"},
    "unit_price": {
        "einzelpreis",
        "e-preis",
        "epreis",
        "preis",
        "ep",
        "stückpreis",
        "stueckpreis",
        "grundpreis",
    },
    "line_total": {
        "gesamtpreis",
        "gesamtbetrag",
        "betrag",
        "summe",
        "wert",
        "g-preis",
        "gpreis",
        "endpreis",
    },
    "tax": {"st", "mwst", "ust", "steuer", "stcode"},
}

TEXT_ROLES = {"desc", "gebinde"}
NUMERIC_ROLES = {"menge", "quantity", "unit_price", "line_total", "extra"}

# Words per page below which we assume a scan and try OCR.
_MIN_WORDS_FOR_TEXT_PAGE = 5


@dataclass
class ParsedLine:
    raw_description: str
    gebinde: str = ""
    menge: float = 0.0  # package count (crates) if the layout has one
    quantity: float = 0.0  # stock units (e.g. bottles); falls back to menge
    unit_price: float | None = None  # per package OR per unit (see flags)
    line_total: float = 0.0
    tax_code: str = ""
    kind: str = "stock"
    flags: list[str] = field(default_factory=list)


@dataclass
class ParsedInvoice:
    supplier_name: str = ""
    invoice_number: str = ""
    invoice_date: date | None = None
    raw_text: str = ""
    lines: list[ParsedLine] = field(default_factory=list)
    table_found: bool = False
    ocr_used: bool = False
    warnings: list[str] = field(default_factory=list)


# --- public entry point --------------------------------------------------------


def parse_invoice_pdf(fileobj) -> ParsedInvoice:
    inv = ParsedInvoice()
    try:
        with pdfplumber.open(fileobj) as pdf:
            page_words: list[list[dict]] = []
            texts: list[str] = []
            for page in pdf.pages:
                words = page.extract_words(keep_blank_chars=False)
                text = page.extract_text() or ""
                if len(words) < _MIN_WORDS_FOR_TEXT_PAGE:
                    ocr_words = _ocr_page_words(fileobj, page.page_number - 1)
                    if ocr_words is not None:
                        inv.ocr_used = True
                        words = ocr_words
                        text = _words_to_text(ocr_words)
                    elif not words:
                        inv.warnings.append(
                            f"Seite {page.page_number}: kein Text und OCR nicht verfügbar."
                        )
                page_words.append(words)
                texts.append(text)

            inv.raw_text = "\n".join(texts)
            _parse_header_fields(inv)

            columns: list[_Column] | None = None
            stopped = False
            for words in page_words:
                if stopped:
                    break
                rows = _group_rows(words)
                header_idx, page_columns = _find_header(rows)
                if page_columns is not None:
                    columns = page_columns
                    data_rows = rows[header_idx + 1 :]
                elif columns is not None:
                    data_rows = rows  # table continues on this page
                else:
                    continue
                inv.table_found = True
                lines, stopped = _parse_rows(data_rows, columns)
                inv.lines.extend(lines)

            if not inv.table_found:
                inv.warnings.append(
                    "Positionstabelle nicht erkannt — bitte Positionen manuell anlegen."
                )
    except Exception:  # never break the upload on a parse failure
        inv.warnings.append("PDF konnte nicht vollständig gelesen werden.")
        return inv
    return inv


# --- OCR (scanned PDFs) ---------------------------------------------------------


def _ocr_page_words(fileobj, page_index: int) -> list[dict] | None:
    """Rasterise one page and OCR it into pdfplumber-shaped word dicts.

    Returns None when the OCR stack (pypdfium2 + pytesseract + tesseract binary)
    is not available — the caller degrades gracefully.
    """
    try:
        import pypdfium2 as pdfium
        import pytesseract
    except ImportError:
        return None
    try:
        fileobj.seek(0)
        doc = pdfium.PdfDocument(fileobj)
        try:
            page = doc[page_index]
            scale = 200 / 72  # 200 dpi
            bitmap = page.render(scale=scale)
            image = bitmap.to_pil()
        finally:
            doc.close()
        data = pytesseract.image_to_data(
            image, lang="deu", config="--psm 6", output_type=pytesseract.Output.DICT
        )
    except Exception:
        return None

    words: list[dict] = []
    for i, text in enumerate(data["text"]):
        text = (text or "").strip()
        if not text:
            continue
        try:
            conf = float(data["conf"][i])
        except (TypeError, ValueError):
            conf = -1.0
        if conf < 30:
            continue
        left, top = data["left"][i], data["top"][i]
        width, height = data["width"][i], data["height"][i]
        words.append(
            {
                "text": text,
                "x0": left / scale,
                "x1": (left + width) / scale,
                "top": top / scale,
                "bottom": (top + height) / scale,
            }
        )
    return words


def _words_to_text(words: list[dict]) -> str:
    lines = []
    for row in _group_rows(words):
        lines.append(" ".join(w["text"] for w in row))
    return "\n".join(lines)


# --- header fields (supplier, number, date) -------------------------------------


def _parse_header_fields(inv: ParsedInvoice):
    text = inv.raw_text
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    if lines:
        inv.supplier_name = lines[0][:160]

    m = re.search(
        r"(?:Beleg|Rechnung(?:s)?|RE)[\s-]*(?:Nr|Nummer)\.?:?\s*([0-9][0-9.\s/-]*)",
        text,
        re.IGNORECASE,
    )
    if m:
        inv.invoice_number = re.sub(r"[.\s]", "", m.group(1)).strip("/-")[:64]

    m = re.search(
        r"(?:Rechnungs)?[Dd]atum:?\s*(\d{1,2})\.(\d{1,2})\.(\d{4})", text
    ) or re.search(r"vom\s+(\d{1,2})\.(\d{1,2})\.(\d{4})", text)
    if m:
        d, mo, y = (int(x) for x in m.groups())
        try:
            inv.invoice_date = date(y, mo, d)
        except ValueError:
            pass


# --- table geometry --------------------------------------------------------------


@dataclass
class _Column:
    role: str
    label: str
    x0: float
    x1: float
    left: float = 0.0  # assignment window (midpoints to neighbours)
    right: float = 0.0


def _group_rows(words: list[dict], tolerance: float = 3.0) -> list[list[dict]]:
    """Cluster words into visual rows by their `top` with a tolerance (handles
    sub-pixel jitter that broke exact-`round()` grouping)."""
    rows: list[list[dict]] = []
    for w in sorted(words, key=lambda x: (x["top"], x["x0"])):
        if rows and abs(rows[-1][0]["top"] - w["top"]) <= tolerance:
            rows[-1].append(w)
        else:
            rows.append([w])
    return [sorted(r, key=lambda x: x["x0"]) for r in rows]


def _normalize_header_token(text: str) -> str:
    return re.sub(r"[^\wäöüß+-]", "", text.lower())


def _role_for_header_word(text: str) -> str | None:
    token = _normalize_header_token(text)
    if not token:
        return None
    for role, names in HEADER_ROLES.items():
        if token in names:
            return role
    return None


def _find_header(rows: list[list[dict]]) -> tuple[int, list[_Column] | None]:
    """Find the first row that looks like the line-item table header."""
    for idx, row in enumerate(rows):
        columns: list[_Column] = []
        seen_roles: set[str] = set()
        for w in row:
            role = _role_for_header_word(w["text"])
            if role is None:
                continue
            # First synonym wins per role ("Gesamt" vs "Gesamtpreis" are
            # distinct tokens, so both can coexist).
            if role in seen_roles and role != "extra":
                continue
            seen_roles.add(role)
            columns.append(_Column(role=role, label=w["text"], x0=w["x0"], x1=w["x1"]))
        if "desc" in seen_roles and ("line_total" in seen_roles or "unit_price" in seen_roles) and len(seen_roles) >= 3:
            columns.sort(key=lambda c: c.x0)
            for i, col in enumerate(columns):
                col.left = (
                    -1e9 if i == 0 else (columns[i - 1].x1 + col.x0) / 2
                )
                col.right = (
                    1e9 if i == len(columns) - 1 else (col.x1 + columns[i + 1].x0) / 2
                )
            return idx, columns
    return -1, None


def _assign_word(word: dict, columns: list[_Column]) -> _Column:
    """Column with the largest horizontal overlap; fallback: nearest window."""
    best, best_overlap = None, 0.0
    for col in columns:
        overlap = min(word["x1"], col.right) - max(word["x0"], col.left)
        if overlap > best_overlap:
            best, best_overlap = col, overlap
    if best is not None:
        return best
    center = (word["x0"] + word["x1"]) / 2
    return min(columns, key=lambda c: abs(center - (c.left + c.right) / 2))


# --- number handling --------------------------------------------------------------

_NUMBER_RE = re.compile(r"^-?\d{1,3}(?:\.\d{3})*(?:,\d+)?-?$|^-?\d+(?:,\d+)?-?$")


def _is_number(token: str) -> bool:
    return bool(_NUMBER_RE.match(token.strip()))


def _num(s: str) -> float | None:
    s = s.strip()
    if not s:
        return None
    negative = s.endswith("-") or s.startswith("-")  # SAP-style trailing minus
    s = s.replace(".", "").replace(",", ".")
    s = re.sub(r"[^0-9.]", "", s)
    if s in ("", "."):
        return None
    try:
        value = float(s)
    except ValueError:
        return None
    return -value if negative else value


# --- row parsing -------------------------------------------------------------------

_GEBINDE_START_RE = re.compile(r"^\d+([.,]\d+)?$")


def _repair_bleed(bycol: dict[str, list[str]], columns: list[_Column]) -> bool:
    """Move description words that bled into the neighbouring column back.

    Two failure modes:
      * gebinde starts with trailing description words ("classic 20 x 0,500")
      * numeric columns caught non-numeric description words ("Schleicher")
    """
    moved = False
    order = [c.role for c in columns]
    if "desc" not in order:
        return False

    # (a) gebinde: everything before the "<n> x …" pattern belongs to the desc.
    geb = bycol.get("gebinde", [])
    if geb:
        start = None
        for i, tok in enumerate(geb):
            nxt = geb[i + 1] if i + 1 < len(geb) else ""
            if (_GEBINDE_START_RE.match(tok) and nxt.lower() == "x") or re.match(
                r"^\d+([.,]\d+)?x", tok.lower()
            ):
                start = i
                break
        if start is None:
            # No package pattern at all -> if nothing is numeric, it is text bleed.
            if geb and not any(_is_number(t) for t in geb):
                bycol.setdefault("desc", []).extend(geb)
                bycol["gebinde"] = []
                moved = True
        elif start > 0:
            bycol.setdefault("desc", []).extend(geb[:start])
            bycol["gebinde"] = geb[start:]
            moved = True

    # (b) numeric roles must not contain words.
    for role in ("menge", "quantity", "unit_price", "line_total"):
        vals = bycol.get(role, [])
        keep, spill = [], []
        for tok in vals:
            (keep if _is_number(tok) else spill).append(tok)
        if spill:
            bycol.setdefault("desc", []).extend(spill)
            bycol[role] = keep
            moved = True
    return moved


def _parse_rows(
    rows: list[list[dict]], columns: list[_Column]
) -> tuple[list[ParsedLine], bool]:
    out: list[ParsedLine] = []
    stopped = False

    for row in rows:
        # Skip repeated headers on follow-up pages.
        roles_in_row = {_role_for_header_word(w["text"]) for w in row}
        if "desc" in roles_in_row and ("line_total" in roles_in_row or "unit_price" in roles_in_row):
            continue

        bycol: dict[str, list[str]] = {}
        for w in row:
            bycol.setdefault(_assign_word(w, columns).role, []).append(w["text"])

        moved = _repair_bleed(bycol, columns)

        desc = " ".join(bycol.get("desc", [])).strip()
        low = desc.lower()

        if not desc:
            continue
        if any(low.startswith(p) for p in STOP_PREFIXES):
            stopped = True
            break

        has_numbers = any(
            bycol.get(role) for role in ("menge", "quantity", "unit_price", "line_total")
        )

        # Wrapped line: description-only fragment right below a data row.
        # Meta notes ("Gratis im Auftrag …", "Lieferschein …") stay separate rows.
        is_meta_note = any(low.startswith(p) for p in META_PREFIXES)
        if not has_numbers and not bycol.get("gebinde") and out and not is_meta_note:
            prev = out[-1]
            prev.raw_description = f"{prev.raw_description} {desc}".strip()
            if "merged_continuation" not in prev.flags:
                prev.flags.append("merged_continuation")
            continue

        menge = _num(" ".join(bycol.get("menge", []))) or 0.0
        quantity = _num(" ".join(bycol.get("quantity", []))) or 0.0
        if quantity == 0.0:
            quantity = menge  # layouts without a separate units column
        line = ParsedLine(
            raw_description=desc,
            gebinde=" ".join(bycol.get("gebinde", [])).strip(),
            menge=menge,
            quantity=quantity,
            unit_price=_num(" ".join(bycol.get("unit_price", []))),
            line_total=_num(" ".join(bycol.get("line_total", []))) or 0.0,
            tax_code=" ".join(bycol.get("tax", [])).strip()[:8],
        )
        if moved:
            line.flags.append("moved_words")
        line.kind = _classify(line)
        _validate(line)
        out.append(line)
    return out, stopped


def _classify(line: ParsedLine) -> str:
    d = line.raw_description.lower()
    if any(d.startswith(p) for p in META_PREFIXES):
        return "meta"
    if any(k in d for k in FEE_KEYWORDS):
        return "fee"
    if (line.line_total or 0) == 0 and (line.quantity or 0) > 0:
        return "free"
    if (line.line_total or 0) == 0 and (line.quantity or 0) == 0:
        return "meta"
    return "stock"


def _validate(line: ParsedLine):
    """Attach plausibility flags for the review UI (never mutate the numbers)."""
    if line.kind not in ("stock", "fee"):
        return
    if line.kind == "stock" and line.unit_price is None:
        line.flags.append("no_price")
        return
    if not line.unit_price or not line.line_total:
        return
    tolerance = 0.05
    per_package = abs(line.menge * line.unit_price - line.line_total) <= tolerance
    per_unit = abs(line.quantity * line.unit_price - line.line_total) <= tolerance
    if not per_package and not per_unit:
        line.flags.append("sum_mismatch")
