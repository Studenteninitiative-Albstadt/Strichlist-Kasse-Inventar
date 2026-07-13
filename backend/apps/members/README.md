# app: members

## Zweck

Mitglieder-Profile und die digitale **Strichliste**. Mitglieder werden ausschließlich vom Admin angelegt
(keine Selbstregistrierung).

## Aktueller Stand (Stubs)

- `MemberProfile` — 1:1 zum User, `pin` (gehasht), `totp_enrolled`. (Die **Ausschuss-Rolle** ist eine
  Django-Gruppe, kein Feld — ein Mitglied kann mehrere Rollen haben.)
- `TallyEntry` — ein Strich (Preisstufe, Menge, Betrag-Snapshot, optional Produkt & Event), UUID-PK.
- `PaymentRequest` — Zahlungsanfrage mit Status + **4-Augen-Feldern** (`requested_by` / `confirmed_by`);
  trägt die Permission `can_confirm_payment`.

## Roadmap

- Member-Endpoints: eigene Strichliste, kleine Analyse-Grafen, Strich hinzufügen (Stufe 1 €/2 €).
- 4-Augen-Bezahlen: serverseitige State-Machine (Bestätiger ≠ Anforderer, `can_confirm_payment`),
  Effekt auf `inventory` + Verbuchung über `payments`, lückenlos in `audit`.

## Gotchas

- Geld-/Bestandsmutation NICHT hier rechnen — Bewegungen über `payments`/`inventory`-Services verbuchen.
- 4-Augen-Regel **serverseitig** erzwingen, niemals nur im UI.
