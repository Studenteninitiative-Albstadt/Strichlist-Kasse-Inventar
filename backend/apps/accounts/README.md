# app: accounts

## Zweck

Identität, Authentifizierung und Berechtigungen. Besitzt das **Custom-User-Model** (`AUTH_USER_MODEL`).

## Aktueller Stand

- `models.User` — ein Benutzer-Table für `bar_staff` / `member` / `admin` (Feld `kind`),
  `username`-basiert, `AbstractBaseUser` + `PermissionsMixin`, eigener `UserManager` (createsuperuser).
- `models.TrustedDevice` — gehashtes Geräte-Token + Ablauf, für PIN-only-Login der Mitglieder.
- `admin` — `User` (angepasste `UserAdmin`) + `TrustedDevice` registriert.
- TOTP-Geräte kommen aus `django_otp.plugins.otp_totp` (in `INSTALLED_APPS`).
- **Rollen = Django-Gruppen** (`Bar`, `Mitglied`, `Ausschuss`, `Admin`), **mehrere pro User möglich**;
  automatisch geseedet via `signals.py` (post_migrate). `can_confirm_payment` → Ausschuss + Admin.
- `User.has_role(name)` / `User.role_names` — Rollen-Helfer. `kind` = nur primäre Login-Art (keine Rechte).

## Roadmap

- Auth-Endpoints unter `apps.accounts.api` (`login` / `logout` / `me`), Session-basiert.
- Eigener Auth-Backend für **Member-PIN + Trusted-Device**, TOTP-Enrollment-Flow (QR via `qrcode`).
- Rollen-Zuweisung im Admin/UI (User ↔ Gruppen) + `/api/auth/me` liefert `role_names`.
- Rate-Limiting + Login-Audit (schreibt nach `apps.audit`).

## Gotchas

- **`AUTH_USER_MODEL` steht in `config/settings/base.py` und muss vor der ersten Migration gesetzt sein.**
- PIN ist nur Komfortfaktor — der eigentliche Besitzfaktor ist das (gehashte, ablaufende) Trusted-Device-Token.
- Siehe `docs/auth.md` für den vollständigen SPA-↔-Django-Auth-Kontrakt.
