<script setup lang="ts">
import { computed, onMounted, ref } from "vue";

import api from "@/api/client";
import TallyTimelineChart from "@/components/TallyTimelineChart.vue";

interface MemberRow {
  id: number;
  display_name: string;
  username: string;
  open_balance: string;
  open_count: number;
}

interface TallyEntry {
  id: string;
  price_tier: string | null;
  quantity: number;
  amount: string;
  product: string | null;
  created_at: string;
  settled_at: string | null;
}

interface MemberTally {
  member: string;
  open_balance: string;
  open_count: number;
  entries: TallyEntry[];
}

const members = ref<MemberRow[]>([]);
const loading = ref(true);
const detail = ref<MemberTally | null>(null);
const detailId = ref<number | null>(null);
const detailLoading = ref(false);
const busy = ref(false);

const message = ref("");
const messageType = ref<"success" | "danger">("success");

const tierLabel: Record<string, string> = {
  tier_1: "1 €",
  tier_2: "2 €",
};

function setMessage(type: "success" | "danger", text: string) {
  messageType.value = type;
  message.value = text;
}

async function loadMembers() {
  loading.value = true;
  try {
    const { data } = await api.get<MemberRow[]>("/members/");
    members.value = data;
  } finally {
    loading.value = false;
  }
}
onMounted(loadMembers);

async function openMember(id: number) {
  detailId.value = id;
  detailLoading.value = true;
  message.value = "";
  try {
    const { data } = await api.get<MemberTally>(`/members/${id}/tally/`);
    detail.value = data;
  } catch {
    detail.value = null;
    setMessage("danger", "Strichliste konnte nicht geladen werden.");
  } finally {
    detailLoading.value = false;
  }
}

async function refreshDetail() {
  await loadMembers();
  if (detailId.value !== null) await openMember(detailId.value);
}

async function adjust() {
  if (detailId.value === null) return;
  const raw = window.prompt(
    "Korrekturbetrag (z. B. -2.50 = Gutschrift, +1.00 = Nachbelastung):",
    "",
  );
  if (raw === null || raw.trim() === "") return;
  const amount = raw.replace(",", ".").trim();
  if (Number.isNaN(Number(amount))) {
    setMessage("danger", "Ungültiger Betrag.");
    return;
  }
  const reason = window.prompt("Grund der Korrektur:", "") ?? "";
  busy.value = true;
  message.value = "";
  try {
    await api.post(`/members/${detailId.value}/tally/correct/`, {
      mode: "adjust",
      amount,
      reason,
    });
    setMessage("success", "Korrektur gebucht.");
    await refreshDetail();
  } catch {
    setMessage("danger", "Korrektur fehlgeschlagen.");
  } finally {
    busy.value = false;
  }
}

async function settle() {
  if (detailId.value === null || !detail.value) return;
  if (
    !window.confirm(
      `Offene Striche von „${detail.value.member}" als manuell beglichen markieren ` +
        `(${eur(detail.value.open_balance)})? Es wird keine Zahlung erzeugt.`,
    )
  )
    return;
  const reason = window.prompt("Grund (z. B. Barzahlung):", "Barzahlung") ?? "";
  busy.value = true;
  message.value = "";
  try {
    await api.post(`/members/${detailId.value}/tally/correct/`, {
      mode: "settle",
      reason,
    });
    setMessage("success", "Offene Striche als beglichen markiert.");
    await refreshDetail();
  } catch {
    setMessage("danger", "Ausgleich fehlgeschlagen.");
  } finally {
    busy.value = false;
  }
}

function eur(v: string | number) {
  return Number(v).toFixed(2).replace(".", ",") + " €";
}
function fmtDate(s: string) {
  return new Date(s).toLocaleString("de-DE", { dateStyle: "short", timeStyle: "short" });
}

const totalOpen = computed(() =>
  members.value.reduce((s, m) => s + Number(m.open_balance), 0),
);
</script>

<template>
  <div>
    <div class="d-flex justify-content-between align-items-center mb-3">
      <h2 class="h5 mb-0">Strichlisten</h2>
      <span class="text-muted small">
        Offen gesamt: <strong>{{ eur(totalOpen) }}</strong>
      </span>
    </div>

    <div v-if="message" class="alert py-2" :class="`alert-${messageType}`">{{ message }}</div>

    <div class="row g-3">
      <!-- Member list -->
      <div class="col-12 col-lg-5">
        <p v-if="loading" class="text-muted">Lädt …</p>
        <div v-else class="list-group">
          <button
            v-for="m in members"
            :key="m.id"
            type="button"
            class="list-group-item list-group-item-action d-flex justify-content-between align-items-center"
            :class="{ active: detailId === m.id }"
            @click="openMember(m.id)"
          >
            <span>
              <span class="fw-semibold">{{ m.display_name || m.username }}</span>
              <span
                class="d-block small"
                :class="detailId === m.id ? 'text-white-50' : 'text-muted'"
              >{{ m.open_count }} Striche offen</span>
            </span>
            <strong :class="{ 'text-danger': detailId !== m.id && Number(m.open_balance) > 0 }">
              {{ eur(m.open_balance) }}
            </strong>
          </button>
          <p v-if="!members.length" class="text-muted small mb-0">Keine Mitglieder.</p>
        </div>
      </div>

      <!-- Member detail -->
      <div class="col-12 col-lg-7">
        <div v-if="detailId === null" class="text-muted">
          Mitglied links wählen, um die Strichliste zu sehen.
        </div>
        <p v-else-if="detailLoading" class="text-muted">Lädt …</p>
        <div v-else-if="detail">
          <div class="d-flex flex-wrap justify-content-between align-items-center mb-2">
            <div>
              <strong>{{ detail.member }}</strong>
              <span class="text-muted small ms-2">
                Offen: {{ eur(detail.open_balance) }} · {{ detail.open_count }} Striche
              </span>
            </div>
            <div class="btn-group btn-group-sm">
              <button
                class="btn btn-outline-secondary"
                type="button"
                :disabled="busy"
                @click="adjust"
              >
                Korrektur
              </button>
              <button
                class="btn btn-outline-secondary"
                type="button"
                :disabled="busy || Number(detail.open_balance) <= 0"
                @click="settle"
              >
                Manuell ausgleichen
              </button>
            </div>
          </div>

          <!-- Consumption timeline (shared component, see components/) -->
          <TallyTimelineChart
            :key="detailId ?? 0"
            :endpoint="`/members/${detailId}/tally/timeline/`"
            class="mb-3"
          />

          <div class="table-responsive">
            <table class="table table-sm align-middle">
              <thead>
                <tr>
                  <th>Art</th>
                  <th>Getippt am</th>
                  <th class="text-end">Betrag</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="e in detail.entries" :key="e.id" :class="{ 'opacity-50': e.settled_at }">
                  <td>
                    <span v-if="e.price_tier" class="badge bg-secondary">
                      {{ tierLabel[e.price_tier] ?? e.price_tier }}
                    </span>
                    <span v-else class="badge bg-info text-dark">Korrektur</span>
                    <span v-if="e.product" class="small text-muted ms-1">{{ e.product }}</span>
                  </td>
                  <td class="small text-muted">{{ fmtDate(e.created_at) }}</td>
                  <td class="text-end">{{ eur(e.amount) }}</td>
                  <td>
                    <span
                      class="badge"
                      :class="e.settled_at ? 'bg-success' : 'bg-warning text-dark'"
                    >
                      {{ e.settled_at ? "beglichen" : "offen" }}
                    </span>
                    <span v-if="e.settled_at" class="small text-muted ms-1 text-nowrap">
                      am {{ fmtDate(e.settled_at) }}
                    </span>
                  </td>
                </tr>
                <tr v-if="!detail.entries.length">
                  <td colspan="4" class="text-muted">Keine Einträge.</td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>
