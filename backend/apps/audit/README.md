# app: audit

## Zweck

Append-only, audit-fähiges Ereignis-Log — das Rückgrat von „alles wird geloggt". Wer hat was wann getan,
inkl. Vorher/Nachher-Zustand.

## Aktueller Stand

- `AuditEvent` — `actor`, `action`, `entity_type`/`entity_id`, `before`/`after` (JSON), `ip_address`,
  `user_agent`, `created_at`. **Append-only**: `save()` blockt Änderungen, `delete()` wirft. UUID-PK.
- `services.record(...)` — der **einzige** Schreibpfad; alle Apps loggen darüber.
- `admin` — `AuditEvent` ist read-only registriert (kein Add/Change/Delete).

## Roadmap

- DB-Trigger als zusätzliche Append-only-Härtung (Phase 2).
- Tamper-Evidence via Hash-Chaining (`prev_hash`).
- Read-Endpoints fürs Admin-Panel (gefiltert, paginiert).

## Gotchas

- Korrektur = **neues** kompensierendes Event, niemals bestehendes editieren.
- Immer über `record(...)` schreiben, nie `AuditEvent.objects.create` direkt in Domain-Code.
