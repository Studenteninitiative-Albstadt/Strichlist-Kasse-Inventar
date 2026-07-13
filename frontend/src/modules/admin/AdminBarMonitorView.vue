<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from "vue";

import api from "@/api/client";

interface BarOrder {
  id: string;
  staff: string;
  state: string;
  total: string;
  submitted_at: string;
  line_count: number;
  can_void: boolean;
}

const orders = ref<BarOrder[]>([]);
const loading = ref(true);
const eventFilter = ref("");
let poller: ReturnType<typeof setInterval> | null = null;

async function load() {
  loading.value = true;
  try {
    const params: Record<string, string> = {};
    const ev = eventFilter.value.trim();
    if (ev) params.event = ev;
    const { data } = await api.get<BarOrder[]>("/bar/orders/", { params });
    orders.value = [...data].sort(
      (a, b) => new Date(b.submitted_at).getTime() - new Date(a.submitted_at).getTime(),
    );
  } finally {
    loading.value = false;
  }
}

onMounted(() => {
  load();
  // Light auto-refresh so the monitor stays current during service.
  poller = setInterval(load, 15000);
});
onBeforeUnmount(() => {
  if (poller) clearInterval(poller);
});

function applyFilter() {
  load();
}
function clearFilter() {
  eventFilter.value = "";
  load();
}

// Admin void — works even after the 30s till window (audited as admin_void).
const voiding = ref<string | null>(null);
const message = ref("");

async function voidOrder(o: BarOrder) {
  if (!window.confirm(`Bestellung über ${eur(o.total)} von ${o.staff} wirklich stornieren?`)) {
    return;
  }
  voiding.value = o.id;
  message.value = "";
  try {
    await api.post(`/bar/orders/${o.id}/void/`);
    await load();
  } catch {
    message.value = "Storno fehlgeschlagen.";
  } finally {
    voiding.value = null;
  }
}

const stateLabel: Record<string, string> = {
  submitted: "Gebucht",
  voided: "Storniert",
  draft: "Entwurf",
};
const stateClass: Record<string, string> = {
  submitted: "bg-success",
  voided: "bg-secondary",
  draft: "bg-light text-dark",
};

function eur(v: string | number) {
  return Number(v).toFixed(2).replace(".", ",") + " €";
}
function fmtTime(s: string) {
  return new Date(s).toLocaleString("de-DE", { dateStyle: "short", timeStyle: "short" });
}

const grandTotal = computed(() =>
  orders.value
    .filter((o) => o.state !== "voided")
    .reduce((s, o) => s + Number(o.total), 0),
);
</script>

<template>
  <div>
    <div class="d-flex flex-wrap justify-content-between align-items-center mb-3 gap-2">
      <h2 class="h5 mb-0">Bar-Monitor</h2>
      <span class="text-muted small">
        Umsatz (ohne Storno): <strong>{{ eur(grandTotal) }}</strong>
      </span>
    </div>

    <div class="d-flex flex-wrap align-items-end gap-2 mb-3">
      <div>
        <label class="form-label small mb-1">Veranstaltung (ID, optional)</label>
        <input
          v-model="eventFilter"
          class="form-control form-control-sm"
          style="max-width: 12rem"
          placeholder="z. B. 3"
          @keyup.enter="applyFilter"
        />
      </div>
      <button class="btn btn-sm btn-primary" type="button" @click="applyFilter">Filtern</button>
      <button
        v-if="eventFilter"
        class="btn btn-sm btn-outline-secondary"
        type="button"
        @click="clearFilter"
      >
        Zurücksetzen
      </button>
      <button class="btn btn-sm btn-link text-decoration-none ms-auto" type="button" @click="load">
        Aktualisieren
      </button>
    </div>

    <div v-if="message" class="alert alert-danger py-2 small">{{ message }}</div>

    <p v-if="loading && !orders.length" class="text-muted">Lädt …</p>
    <div v-else class="table-responsive">
      <table class="table table-sm align-middle">
        <thead>
          <tr>
            <th>Zeit</th>
            <th>Bar-Kraft</th>
            <th class="text-end">Positionen</th>
            <th class="text-end">Summe</th>
            <th>Status</th>
            <th></th>
          </tr>
        </thead>
        <tbody>
          <tr
            v-for="o in orders"
            :key="o.id"
            :class="{ 'opacity-50': o.state === 'voided' }"
          >
            <td class="text-nowrap">{{ fmtTime(o.submitted_at) }}</td>
            <td>{{ o.staff }}</td>
            <td class="text-end">{{ o.line_count }}</td>
            <td class="text-end">{{ eur(o.total) }}</td>
            <td>
              <span class="badge" :class="stateClass[o.state] ?? 'bg-light text-dark'">
                {{ stateLabel[o.state] ?? o.state }}
              </span>
            </td>
            <td class="text-end">
              <button
                v-if="o.state === 'submitted'"
                class="btn btn-outline-danger btn-sm"
                type="button"
                :disabled="voiding === o.id"
                @click="voidOrder(o)"
              >
                {{ voiding === o.id ? "Storniere …" : "Stornieren" }}
              </button>
            </td>
          </tr>
          <tr v-if="!orders.length">
            <td colspan="6" class="text-muted">Keine Bestellungen.</td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
</template>
