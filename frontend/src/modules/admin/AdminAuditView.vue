<script setup lang="ts">
import { onMounted, ref } from "vue";

import api from "@/api/client";

interface AuditEvent {
  id: string;
  created_at: string;
  actor: string | null;
  action: string;
  entity_type: string;
  entity_id: string | null;
  entity_label: string | null;
  before: Record<string, unknown> | null;
  after: Record<string, unknown> | null;
  ip_address: string | null;
  user_agent: string;
}

interface AuditResponse {
  count: number;
  results: AuditEvent[];
}

const PAGE_SIZE = 50;

const events = ref<AuditEvent[]>([]);
const count = ref(0);
const offset = ref(0);
const loading = ref(false);
const expanded = ref<Set<string>>(new Set());

type Range = "24h" | "7d" | "30d" | "all";

const filters = ref<{ action: string; entity_type: string; actor: string; range: Range }>({
  action: "",
  entity_type: "",
  actor: "",
  range: "24h", // sensible default: last 24 hours
});

const rangeOptions: { id: Range; label: string }[] = [
  { id: "24h", label: "Letzte 24 h" },
  { id: "7d", label: "Letzte 7 Tage" },
  { id: "30d", label: "Letzte 30 Tage" },
  { id: "all", label: "Gesamt" },
];

function sinceForRange(r: Range): string | null {
  const hours: Record<Exclude<Range, "all">, number> = { "24h": 24, "7d": 168, "30d": 720 };
  if (r === "all") return null;
  return new Date(Date.now() - hours[r] * 3600 * 1000).toISOString();
}

// Machine action codes -> German labels (fallback: raw code).
const actionLabel: Record<string, string> = {
  "auth.login": "Anmeldung",
  "auth.login.fail": "Anmeldung fehlgeschlagen",
  "auth.logout": "Abmeldung",
  "accounts.totp.enroll": "2FA-Einrichtung gestartet",
  "accounts.totp.verify": "2FA-Code geprüft",
  "accounts.trusted_device.revoke": "Vertrautes Gerät entfernt",
  "accounts.user.create": "Nutzer angelegt",
  "accounts.user.update": "Nutzer geändert",
  "accounts.user.delete": "Nutzer deaktiviert",
  "member.tally.add": "Strich eingetragen",
  "member.tally.undo": "Strich storniert (Gegenbuchung)",
  "member.tally.correct.adjust": "Strichliste korrigiert",
  "member.tally.correct.settle": "Strichliste manuell ausgeglichen",
  "member.payment_request.create": "Zahlungsanfrage erstellt",
  "member.payment_request.confirm": "Zahlung bestätigt (4-Augen)",
  "member.payment_request.confirm.fail": "4-Augen-Bestätigung fehlgeschlagen",
  "member.payment_request.cancel": "Zahlungsanfrage storniert",
  "payment.capture": "Zahlung gebucht",
  "bar.order.submit": "Bar-Bestellung gebucht",
  "bar.order.void": "Bar-Bestellung storniert",
  "catalog.category.create": "Kategorie angelegt",
  "catalog.category.update": "Kategorie geändert",
  "catalog.category.delete": "Kategorie gelöscht",
  "catalog.product.create": "Produkt angelegt",
  "catalog.product.update": "Produkt geändert",
  "catalog.product.delete": "Produkt gelöscht",
  "catalog.price.create": "Preis gesetzt",
  "catalog.kiosk_token.create": "Kiosk-Link erstellt",
  "catalog.kiosk_token.revoke": "Kiosk-Link widerrufen",
  "event.create": "Veranstaltung angelegt",
  "event.update": "Veranstaltung geändert",
  "event.delete": "Veranstaltung gelöscht",
  "event.activate": "Veranstaltung aktiviert",
  "event.group.create": "Getränkegruppe angelegt",
  "event.group.update": "Getränkegruppe geändert",
  "event.group.delete": "Getränkegruppe gelöscht",
  "inventory.invoice.upload": "Rechnung hochgeladen",
  "inventory.invoice.confirm": "Rechnung in Bestand gebucht",
  "inventory.stock.correct": "Bestand korrigiert",
};

// German field names inside the before/after payloads.
const fieldLabel: Record<string, string> = {
  member: "Mitglied (betroffen)",
  requested_by: "Angefordert von",
  admin_void: "Admin-Storno",
  amount: "Betrag",
  state: "Status",
  tier: "Preisstufe",
  qty: "Anzahl",
  reason: "Grund",
  entries_settled: "getilgte Striche",
  payment_id: "Zahlungs-ID",
  reversal_id: "Gegenbuchungs-ID",
  username: "Benutzername",
  second_factor: "Zweitfaktor",
  lines: "Positionen",
  supplier: "Lieferant",
  posted_lines: "gebuchte Positionen",
  label: "Bezeichnung",
  provider: "Zahlungsart",
  success: "Erfolg",
  confirmed: "bestätigt",
};

async function load(reset: boolean) {
  loading.value = true;
  try {
    if (reset) {
      offset.value = 0;
    }
    expanded.value = new Set();
    const params: Record<string, string | number> = {
      limit: PAGE_SIZE,
      offset: offset.value,
    };
    if (filters.value.action.trim()) params.action = filters.value.action.trim();
    if (filters.value.entity_type.trim()) params.entity_type = filters.value.entity_type.trim();
    if (filters.value.actor.trim()) params.actor = filters.value.actor.trim();
    const since = sinceForRange(filters.value.range);
    if (since) params.since = since;

    const { data } = await api.get<AuditResponse>("/audit/events/", { params });
    count.value = data.count;
    events.value = data.results;
  } finally {
    loading.value = false;
  }
}

function applyFilters() {
  load(true);
}

function resetFilters() {
  filters.value = { action: "", entity_type: "", actor: "", range: "24h" };
  load(true);
}

// --- page-based navigation ---
const page = () => Math.floor(offset.value / PAGE_SIZE) + 1;
const pages = () => Math.max(1, Math.ceil(count.value / PAGE_SIZE));

function goPage(delta: number) {
  const next = Math.min(Math.max(0, offset.value + delta * PAGE_SIZE), (pages() - 1) * PAGE_SIZE);
  if (next === offset.value) return;
  offset.value = next;
  load(false);
}

onMounted(() => load(true));

function toggle(id: string) {
  const next = new Set(expanded.value);
  if (next.has(id)) next.delete(id);
  else next.add(id);
  expanded.value = next;
}

function hasDetails(e: AuditEvent): boolean {
  return !!(e.before && Object.keys(e.before).length) || !!(e.after && Object.keys(e.after).length);
}

function entries(obj: Record<string, unknown> | null): [string, string][] {
  if (!obj) return [];
  return Object.entries(obj).map(([k, v]) => [
    fieldLabel[k] ?? k,
    typeof v === "object" ? JSON.stringify(v) : String(v),
  ]);
}

function objectText(e: AuditEvent): string {
  if (e.entity_label) return e.entity_label;
  if (e.entity_type && e.entity_id) {
    return `${e.entity_type} #${e.entity_id.slice(0, 8)}`;
  }
  return "—";
}

function fmtDate(s: string) {
  return new Date(s).toLocaleString("de-DE", { dateStyle: "short", timeStyle: "medium" });
}
</script>

<template>
  <div>
    <div class="d-flex justify-content-between align-items-center mb-3">
      <h2 class="h5 mb-0">Audit-Log</h2>
      <span class="text-muted small">{{ count }} Ereignisse gesamt</span>
    </div>

    <form class="row g-2 align-items-end mb-3" @submit.prevent="applyFilters">
      <div class="col-12 col-sm-4 col-lg-2">
        <label class="form-label small mb-1">Zeitraum</label>
        <select v-model="filters.range" class="form-select form-select-sm" @change="applyFilters">
          <option v-for="r in rangeOptions" :key="r.id" :value="r.id">{{ r.label }}</option>
        </select>
      </div>
      <div class="col-12 col-sm-4 col-lg-3">
        <label class="form-label small mb-1">Aktion</label>
        <input
          v-model="filters.action"
          class="form-control form-control-sm"
          type="text"
          placeholder="z. B. member.tally.add"
          list="audit-actions"
        />
        <datalist id="audit-actions">
          <option v-for="(label, code) in actionLabel" :key="code" :value="code">
            {{ label }}
          </option>
        </datalist>
      </div>
      <div class="col-12 col-sm-4 col-lg-3">
        <label class="form-label small mb-1">Objekt-Typ</label>
        <input
          v-model="filters.entity_type"
          class="form-control form-control-sm"
          type="text"
          placeholder="z. B. members.TallyEntry"
        />
      </div>
      <div class="col-12 col-sm-4 col-lg-2">
        <label class="form-label small mb-1">Akteur</label>
        <input
          v-model="filters.actor"
          class="form-control form-control-sm"
          type="text"
          placeholder="z. B. alice"
        />
      </div>
      <div class="col-12 col-lg-2 d-flex gap-2">
        <button class="btn btn-primary btn-sm" type="submit" :disabled="loading">Filtern</button>
        <button
          class="btn btn-outline-secondary btn-sm"
          type="button"
          :disabled="loading"
          @click="resetFilters"
        >
          Zurücksetzen
        </button>
      </div>
    </form>

    <div class="table-responsive">
      <table class="table table-sm align-middle">
        <thead>
          <tr>
            <th style="width: 2rem"></th>
            <th>Zeit</th>
            <th>Akteur</th>
            <th>Aktion</th>
            <th>Objekt</th>
            <th>IP</th>
          </tr>
        </thead>
        <tbody>
          <template v-for="e in events" :key="e.id">
            <tr
              :class="{ 'cursor-pointer': hasDetails(e) }"
              @click="hasDetails(e) && toggle(e.id)"
            >
              <td class="text-muted small">
                <span v-if="hasDetails(e)">{{ expanded.has(e.id) ? "▾" : "▸" }}</span>
              </td>
              <td class="text-nowrap small">{{ fmtDate(e.created_at) }}</td>
              <td>{{ e.actor || "—" }}</td>
              <td>
                <span :title="e.action">{{ actionLabel[e.action] ?? e.action }}</span>
              </td>
              <td class="small" :title="e.entity_type + ' · ' + (e.entity_id ?? '')">
                {{ objectText(e) }}
              </td>
              <td class="small text-muted">{{ e.ip_address || "—" }}</td>
            </tr>
            <tr v-if="expanded.has(e.id)" :key="e.id + '-details'">
              <td></td>
              <td colspan="5" class="bg-body-tertiary">
                <div class="row g-3 py-1 small">
                  <div v-if="entries(e.before).length" class="col-12 col-md-6">
                    <div class="fw-semibold mb-1">Vorher</div>
                    <table class="table table-sm table-borderless mb-0">
                      <tbody>
                        <tr v-for="[k, v] in entries(e.before)" :key="k">
                          <td class="text-muted" style="width: 40%">{{ k }}</td>
                          <td>{{ v }}</td>
                        </tr>
                      </tbody>
                    </table>
                  </div>
                  <div v-if="entries(e.after).length" class="col-12 col-md-6">
                    <div class="fw-semibold mb-1">Nachher</div>
                    <table class="table table-sm table-borderless mb-0">
                      <tbody>
                        <tr v-for="[k, v] in entries(e.after)" :key="k">
                          <td class="text-muted" style="width: 40%">{{ k }}</td>
                          <td>{{ v }}</td>
                        </tr>
                      </tbody>
                    </table>
                  </div>
                  <div class="col-12 text-muted" style="font-size: 0.72rem">
                    Referenz: {{ e.entity_type || "—" }} · {{ e.entity_id || "—" }}
                    <span v-if="e.user_agent"> · Gerät: {{ e.user_agent.slice(0, 80) }}</span>
                  </div>
                </div>
              </td>
            </tr>
          </template>
          <tr v-if="!events.length && !loading">
            <td colspan="6" class="text-muted">Keine Ereignisse.</td>
          </tr>
          <tr v-if="loading && !events.length">
            <td colspan="6" class="text-muted">Lädt …</td>
          </tr>
        </tbody>
      </table>
    </div>

    <div v-if="count > PAGE_SIZE" class="d-flex justify-content-center align-items-center gap-3">
      <button
        class="btn btn-outline-secondary btn-sm"
        type="button"
        :disabled="loading || offset === 0"
        @click="goPage(-1)"
      >
        ← Zurück
      </button>
      <span class="small text-muted">Seite {{ page() }} von {{ pages() }}</span>
      <button
        class="btn btn-outline-secondary btn-sm"
        type="button"
        :disabled="loading || offset + PAGE_SIZE >= count"
        @click="goPage(1)"
      >
        Weiter →
      </button>
    </div>
  </div>
</template>

<style scoped>
.cursor-pointer {
  cursor: pointer;
}
</style>
