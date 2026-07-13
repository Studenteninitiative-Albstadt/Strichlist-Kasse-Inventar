<script setup lang="ts">
import { onMounted, ref } from "vue";

import api from "@/api/client";

interface Payment {
  id: string;
  amount: string;
  currency: string;
  provider: string;
  provider_label: string;
  state: string;
  state_label: string;
  initiated_by: string | null;
  confirmed_by: string | null;
  created_at: string;
}
interface PaymentList {
  count: number;
  total: string;
  results: Payment[];
}

const data = ref<PaymentList | null>(null);
const loading = ref(false);
const provider = ref("");
const from = ref("");
const to = ref("");
const offset = ref(0);
const LIMIT = 50;

async function load() {
  loading.value = true;
  try {
    const params: Record<string, string | number> = { limit: LIMIT, offset: offset.value };
    if (provider.value) params.provider = provider.value;
    if (from.value) params.from = from.value;
    if (to.value) params.to = to.value;
    const res = await api.get<PaymentList>("/payments/", { params });
    data.value = res.data;
  } finally {
    loading.value = false;
  }
}
onMounted(load);

function applyFilter() {
  offset.value = 0;
  load();
}
function page(delta: number) {
  offset.value = Math.max(0, offset.value + delta * LIMIT);
  load();
}

function eur(v: string) {
  return Number(v).toFixed(2).replace(".", ",") + " €";
}
function fmtDate(s: string) {
  return new Date(s).toLocaleString("de-DE", { dateStyle: "short", timeStyle: "short" });
}
const stateClass: Record<string, string> = {
  captured: "bg-success",
  pending: "bg-warning text-dark",
  authorized: "bg-info text-dark",
  failed: "bg-danger",
  refunded: "bg-secondary",
};
</script>

<template>
  <div>
    <div class="d-flex flex-wrap justify-content-between align-items-end gap-2 mb-3">
      <h2 class="h5 mb-0">Zahlungen</h2>
      <form class="d-flex flex-wrap gap-2 align-items-end" @submit.prevent="applyFilter">
        <div>
          <label class="form-label small mb-1">Art</label>
          <select v-model="provider" class="form-select form-select-sm">
            <option value="">Alle</option>
            <option value="member_tally">Strichliste</option>
            <option value="cash">Bar</option>
            <option value="sumup">SumUp</option>
          </select>
        </div>
        <div>
          <label class="form-label small mb-1">Von</label>
          <input v-model="from" type="date" class="form-control form-control-sm" />
        </div>
        <div>
          <label class="form-label small mb-1">Bis</label>
          <input v-model="to" type="date" class="form-control form-control-sm" />
        </div>
        <button class="btn btn-outline-secondary btn-sm" type="submit">Filtern</button>
      </form>
    </div>

    <p v-if="loading" class="text-muted small">Lädt …</p>
    <template v-else-if="data">
      <p class="small text-muted mb-2">
        {{ data.count }} Zahlungen · Summe <strong>{{ eur(data.total) }}</strong>
      </p>

      <div class="table-responsive">
        <table class="table table-sm align-middle">
          <thead>
            <tr>
              <th>Zeitpunkt</th>
              <th>Art</th>
              <th class="text-end">Betrag</th>
              <th>Status</th>
              <th>Angefordert von</th>
              <th>Bestätigt von</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="p in data.results" :key="p.id">
              <td class="small">{{ fmtDate(p.created_at) }}</td>
              <td class="small">{{ p.provider_label }}</td>
              <td class="text-end fw-semibold">{{ eur(p.amount) }}</td>
              <td>
                <span class="badge" :class="stateClass[p.state] ?? 'bg-light text-dark'">
                  {{ p.state_label }}
                </span>
              </td>
              <td class="small">{{ p.initiated_by ?? "—" }}</td>
              <td class="small">{{ p.confirmed_by ?? "—" }}</td>
            </tr>
            <tr v-if="!data.results.length">
              <td colspan="6" class="text-muted small">Keine Zahlungen im Zeitraum.</td>
            </tr>
          </tbody>
        </table>
      </div>

      <div v-if="data.count > LIMIT" class="d-flex gap-2">
        <button class="btn btn-outline-secondary btn-sm" :disabled="offset === 0" @click="page(-1)">
          ← Zurück
        </button>
        <button
          class="btn btn-outline-secondary btn-sm"
          :disabled="offset + LIMIT >= data.count"
          @click="page(1)"
        >
          Weiter →
        </button>
      </div>
    </template>
  </div>
</template>
