# app: payments

## Zweck

Zahlungs-Abstraktion. Aktuell keine Kartenzahlung — aber so gebaut, dass SumUp & Co. später **additiv**
ergänzt werden können (neuer Enum-Wert + neue Provider-Klasse, **kein** Schema-Umbau).

## Aktueller Stand (Stubs)

- `Payment` — Betrag, Währung, `provider` (cash / member_tally / sumup), `provider_ref`, `state`-Machine,
  `initiated_by` / `confirmed_by`, Verknüpfung zu `bar.Order` **oder** `members.PaymentRequest`. UUID-PK.
- `providers/base.py` — `PaymentProviderStrategy` (authorize/capture).
- `providers/cash.py` — `CashProvider` (einzige aktive Implementierung).

## Roadmap

- Settlement-Service (provider-agnostisch), schreibt immer ein `audit.AuditEvent`.
- `providers/sumup.py` für die spätere Kartenzahlung.

## Gotchas

- Keine „cash"-Annahmen in den Settlement-Pfad hardcoden — immer über die Strategy gehen.
