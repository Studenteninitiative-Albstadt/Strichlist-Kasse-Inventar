# Roadmap

> Status: **Phasen 0–5 umgesetzt.** Offen: Phase 6 (SumUp, optional) + Hardening-Punkte unten.

## Phase 0 — Grundgerüst ✅
- Monorepo, Docker-Compose (db/backend/frontend + nginx-Prod), Settings-Split, 10 modulare Django-Apps
  mit Stub-Modellen, Custom-User, Audit-Backbone, Payment-Provider-Seam.
- Vue-SPA: Design-System, Logos, rollen-geschütztes Routing, leere Rollen-Shells, Stub-Login.

## Phase 1 — Auth echt ✅
- Session-Endpoints (`/api/auth/login|logout|me`), PIN-Fallback für Mitglieder.
- TOTP-Enrollment (QR) + Zweitfaktor beim Login + Trusted-Device-Cookie
  (`/api/auth/devices/`, 6 Monate, httpOnly, nur Hash in der DB).
- Admin: TOTP im Django-Admin via `OTPAdminSite` (nur Prod, `ADMIN_OTP_ENFORCED`).
- Login-Audit (Erfolg + Fehlversuch + Logout), Rate-Limiting (DRF + nginx, auch `/admin/`).

## Phase 2 — Katalog & Bar-POS ✅
- Katalog-Pflege, POS-Kachel-Grid, Longdrink-Builder, Wildcard (Dialog statt prompt).
- Submit → Order/Lines + `StockMovement` + `AuditEvent` in einer Transaktion, 30-s-Storno.

## Phase 3 — Strichliste (Member) ✅
- Striche (1 €/2 €), Stats. **Undo = Gegenbuchung** (append-only, nie Löschung).
- 4-Augen-Bezahlen: max. 1 offene Anfrage (DB-Constraint), `select_for_update`,
  Betrag wird beim Bestätigen neu berechnet (Payment == getilgte Schuld), Cancel-Endpoint.

## Phase 4 — Inventar & Analysen ✅
- Bestandsübersicht (Σ Bewegungen), Korrekturen, Inventur, Admin-Analysen, Zahlungs-Liste.

## Phase 5 — Rechnungs-Ingest ✅
- Parser v2: generische Spaltenerkennung (Header-Synonyme, Span-Overlap), mehrseitige
  Rechnungen, mehrzeilige Positionen, Plausibilitäts-Flags (`sum_mismatch`, …) im Review-UI.
- OCR-Fallback für Scans (Tesseract + pypdfium2, `deu`; im Backend-Image enthalten).

## Kiosk-Getränkekarte ✅ (nachträglich ergänzt)
- `/karte?key=…`: dunkle TV-Ansicht im SIA-Look, Auto-Rotation der Kategorien, Auto-Refresh.
- Zeigt bei aktiver Veranstaltung deren Getränkegruppen, sonst den Katalog; ausverkaufte
  Artikel (Bestand ≤ 0) werden markiert; Specials hervorgehoben.
- Zugriff über widerrufbare Kiosk-Links (Admin → Getränke → „Getränkekarte (Kiosk-Bildschirme)").

## Phase 6 — Kartenzahlung (optional, offen)
- `payments/providers/sumup.py` als zusätzlicher Provider (additiv, kein Schema-Umbau).
- Lese-API `/api/payments/` existiert bereits.

## Querschnitt
- ✅ Tests (pytest-django: Geldflüsse, 2FA, Parser · Vitest: Auth-Store, CSRF/401-Interceptor)
- ✅ CI (GitHub Actions: ruff + Migrations-Check + pytest · vue-tsc + Vitest + Build)
- ✅ Committete Migrationen (entrypoint macht nur noch `migrate`)
- Offen: Audit-Hash-Chaining, DB-Trigger gegen Updates auf Ledger-Tabellen, TLS-Zertifikat
  einspielen (nginx-Template vorbereitet), `seed_demo` NIE in Prod ausführen.
