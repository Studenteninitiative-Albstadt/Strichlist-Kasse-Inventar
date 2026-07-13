# Authentifizierung & Autorisierung

## Grundsatzentscheidung: Session-Auth, nicht JWT

Die SPA spricht **same-origin** (über nginx) mit Django und authentifiziert per **Session-Cookie
(httpOnly) + CSRF**. Begründung für ein internes, auditiertes Tool:

- httpOnly-Cookie ist für JS nicht lesbar → robuster gegen Token-Diebstahl via XSS als JWT im localStorage.
- Server-seitige Sessions = **sofortige Sperrbarkeit** (Schicht beenden, Gerät kicken).
- Same-origin macht CSRF unkompliziert; DRF unterstützt `SessionAuthentication` nativ.

### SPA-↔-Django-Kontrakt (CSRF)

- axios mit `withCredentials: true`.
- Bei unsicheren Methoden (POST/PUT/PATCH/DELETE) spiegelt der Client das `csrftoken`-Cookie als
  Header `X-CSRFToken` (siehe `frontend/src/api/client.ts`).
- Django: `CSRF_COOKIE_HTTPONLY = False` (Client muss es lesen), `CSRF_TRUSTED_ORIGINS` korrekt setzen,
  in Prod `*_COOKIE_SECURE = True`, `SameSite=Lax`.
- Klassische Falle: „Dev ok, Prod 403" → fast immer falsche `CSRF_TRUSTED_ORIGINS`/`Secure`/`SameSite`.

## Custom User (accounts.User)

Ein Benutzer-Table mit `username`, `display_name` und `kind ∈ {bar_staff, member, admin}`.
**Muss vor der ersten Migration stehen** (in `config/settings/base.py`: `AUTH_USER_MODEL = "accounts.User"`).

**Rollen = Django-Gruppen** (`Bar`, `Mitglied`, `Ausschuss`, `Admin`) — eine Person kann **mehrere**
gleichzeitig haben (z. B. Mitglied + Bar + Ausschuss). Die Gruppen werden automatisch geseedet
(`apps.accounts.signals`, post_migrate); `can_confirm_payment` wird an Ausschuss + Admin vergeben.
Berechtigungen kommen aus den Gruppen — **`kind` ist nur die primäre Login-Art**, nicht die Rechte-Quelle.
Helfer: `User.has_role("Ausschuss")`, `User.role_names`.

## Die drei Flows

### Bar-Personal — pro Mitarbeiter
Eigener `User` in Gruppe `Bar`, Login mit Benutzername + Passwort zu Schichtbeginn. Jede `bar.Order.staff`
und jedes `audit.AuditEvent.actor` ist diese Person → namentliche Zuordnung im Audit.

### Mitglied — PIN + Trusted-Device + einmaliges TOTP
- PIN gegen `MemberProfile.pin` (Django-Hasher, **nie** Klartext).
- Erstes Login auf einem Gerät: TOTP-Enrollment (QR via `qrcode` + `django-otp`/`TOTPDevice`) →
  Server setzt gehashtes `TrustedDevice`-Token als httpOnly-Cookie (Standard ~6 Monate,
  `TRUSTED_DEVICE_MAX_AGE_DAYS`).
- Danach auf dem Gerät: nur PIN + gültiges Trusted-Device-Cookie. Unbekanntes Gerät → TOTP erneut.
- PIN = Komfortfaktor; Trusted-Device-Token = eigentlicher Besitzfaktor; TOTP = Bootstrap/Recovery.
- PIN-Versuche werden rate-limitiert und ins Audit geschrieben.

### Admin — Passwort + TOTP
Starkes Passwort + verpflichtendes TOTP (`otp_required`), auch fürs Django-`/admin/` (`OTPAdminSite`).

## 4-Augen-Bezahlen

Im Datenmodell + Permission gelöst, nicht in der Auth:
- `members.PaymentRequest` startet `pending`.
- Bestätigung durch einen **zweiten** authentifizierten User mit Permission `can_confirm_payment`
  (idealerweise Gruppe `Ausschuss`).
- **Serverseitig** erzwingen: `confirmed_by ≠ requested_by` **und** Permission vorhanden.
- Jede Transition schreibt ein `audit.AuditEvent`; Verbuchung über `payments` + `inventory`.

## Status im Grundgerüst

Login-UI + Rollen-Routing stehen; der Login ist noch ein **Client-Stub** (`stores/auth.ts`). Die echten
Endpoints (`/api/auth/login|logout|me`, Auth-Backends, TOTP-Enrollment) folgen — der Client-Kontrakt
liegt bereits in `frontend/src/api/auth.ts`.
