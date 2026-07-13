# Frontend (Vue 3 + Vite + TypeScript + Bootstrap)

Modulare SPA der SIA-App. Drei Rollen-Bereiche (Bar / Member / Admin) hinter rollen-geschütztem Routing,
Session-basiert gegen die Django-API.

## Aktueller Stand

Alle drei Rollenbereiche sind funktional: Bar-POS (Kacheln, Longdrink-Builder, Wildcard-Dialog,
30-s-Storno), Mitglieder-Strichliste (Striche, Undo als Gegenbuchung, 4-Augen-Bezahlen, 2FA +
vertraute Geräte) und Admin (Nutzer, Strichlisten, Zahlungen, Katalog, Inventar, Rechnungs-OCR,
Veranstaltungen, Bar-Monitor, Analysen, Audit-Log). Session-Login mit TOTP-Zweitfaktor.

## Struktur

```
src/
├── main.ts                 # App-Bootstrap (Pinia, Router, SCSS, Bootstrap-JS)
├── App.vue                 # nur <router-view/>
├── assets/logos/           # die 3 SIA-SVGs
├── styles/                 # _variables.scss (Brand→Bootstrap) · _theme.scss · main.scss
├── router/index.ts         # Routen + globaler Auth-/Rollen-Guard
├── stores/auth.ts          # Pinia-Auth-Store (Identität, Rolle)
├── api/                    # client.ts (axios+CSRF) · auth.ts (API-Kontrakt)
├── composables/            # useSession()
├── components/             # AppLogo · AppNavbar · BaseCard (wiederverwendbar)
├── layouts/                # AuthLayout (dunkel) · AppLayout (Navbar + Content)
└── modules/                # auth/ · bar/ · member/ · admin/ (je Bereich)
```

## Design-System (Corporate Design)

- **Farben:** Akzent `#CB2957` · Schwarz/Weiß · Grau `#DDDDDD`/`#EEEEEE`. In Vue-Dateien niemals
  hex-kodieren — CSS-Token `var(--sia-accent)` bzw. Klassen `badge-sia` / `text-sia` / `bg-sia-soft`
  verwenden (definiert in `_theme.scss`).
- **Schrift:** Inter (self-hosted via `@fontsource-variable/inter`, CSP-konform).
- **Buttons:** `btn-primary` = die eine Hauptaktion · `btn-outline-secondary` = Sekundäraktionen ·
  `btn-outline-danger` = destruktiv · `btn-link` = tertiär inline.
- **Logos:** weiße Varianten für dunkle Flächen (Login, Navbar), schwarze Varianten
  (`*_black.svg`) für helle Flächen. `<AppLogo variant="login|navbar" tone="light|dark" />`.
- **Favicon/PWA:** `public/favicon.svg` (Bildmarke auf Akzentfläche), `theme-color` in `index.html`.
- `_variables.scss` überschreibt Bootstrap **vor** dem Bootstrap-Import;
  Reihenfolge in `main.scss`: `fonts → functions → variables → bootstrap → theme`.
- Wiederverwendbare Bausteine in `_theme.scss`: `.sia-tile` (POS-Kacheln), `.sia-stroke-btn`
  (Strich-Buttons), `.sia-admin-tabs` (scrollbare Tabs), `.sia-modal*` (Dialoge), `.sia-navbar`.

## Neues Modul hinzufügen

1. `src/modules/<bereich>/XyzView.vue` anlegen.
2. Route in `src/router/index.ts` als Kind von `AppLayout` mit `meta.role` ergänzen.
3. Gemeinsame Bausteine aus `components/` wiederverwenden.

## Gotchas

- Session-Auth läuft über `api/auth.ts` (`/api/auth/login|logout|me`) inkl. TOTP-Zweitfaktor und
  Trusted-Device-Cookie. Siehe `docs/auth.md`.
- Der Vite-Dev-Proxy zeigt auf `http://backend:8000` (docker-compose-Servicename). Außerhalb von Docker
  muss das Ziel angepasst werden.
- CSRF: `api/client.ts` spiegelt das `csrftoken`-Cookie als `X-CSRFToken` bei unsicheren Methoden.
- Alle Builds laufen im `node:22`-Container (Vite 6 braucht Node ≥ 20; der Host hat ggf. nur Node 18).
