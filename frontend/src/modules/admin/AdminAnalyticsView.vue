<script setup lang="ts">
import { computed, onMounted, ref } from "vue";

import api from "@/api/client";

interface DayBucket {
  day: string;
  total: string;
  count: number;
}
interface ProductBucket {
  product_id: number | null;
  label: string;
  total: string;
  quantity: number;
}
interface Revenue {
  total: string;
  order_count: number;
  by_day: DayBucket[];
  by_product: ProductBucket[];
}

const data = ref<Revenue | null>(null);
const loading = ref(true);
const failed = ref(false);

const dateFrom = ref("");
const dateTo = ref("");

async function load() {
  loading.value = true;
  failed.value = false;
  try {
    const params: Record<string, string> = {};
    if (dateFrom.value) params.from = dateFrom.value;
    if (dateTo.value) params.to = dateTo.value;
    const res = await api.get<Revenue>("/analytics/revenue/", { params });
    data.value = res.data;
  } catch {
    failed.value = true;
  } finally {
    loading.value = false;
  }
}
onMounted(load);

function resetRange() {
  dateFrom.value = "";
  dateTo.value = "";
  load();
}

function eur(v: string | number) {
  return Number(v).toFixed(2).replace(".", ",") + " €";
}
function fmtDay(s: string) {
  return new Date(s).toLocaleDateString("de-DE", {
    day: "2-digit",
    month: "2-digit",
    year: "2-digit",
  });
}

const byDay = computed(() => data.value?.by_day ?? []);
const maxDayTotal = computed(() =>
  Math.max(1, ...byDay.value.map((d) => Number(d.total))),
);
const topProducts = computed(() => (data.value?.by_product ?? []).slice(0, 15));
</script>

<template>
  <div>
    <div class="d-flex justify-content-between align-items-center mb-3">
      <h2 class="h5 mb-0">Analysen</h2>
    </div>

    <!-- Date range filter -->
    <form class="row g-2 align-items-end mb-3" @submit.prevent="load">
      <div class="col-auto">
        <label class="form-label small mb-1" for="ana-from">Von</label>
        <input id="ana-from" v-model="dateFrom" type="date" class="form-control form-control-sm" />
      </div>
      <div class="col-auto">
        <label class="form-label small mb-1" for="ana-to">Bis</label>
        <input id="ana-to" v-model="dateTo" type="date" class="form-control form-control-sm" />
      </div>
      <div class="col-auto">
        <button class="btn btn-primary btn-sm" type="submit" :disabled="loading">Anwenden</button>
      </div>
      <div class="col-auto">
        <button
          class="btn btn-outline-secondary btn-sm"
          type="button"
          :disabled="loading || (!dateFrom && !dateTo)"
          @click="resetRange"
        >
          Zurücksetzen
        </button>
      </div>
    </form>

    <p v-if="loading" class="text-muted">Lädt …</p>
    <p v-else-if="failed" class="text-muted">Analysen konnten nicht geladen werden.</p>
    <div v-else-if="data">
      <!-- Totals -->
      <div class="row g-3 mb-3">
        <div class="col-12 col-sm-6">
          <div class="card h-100">
            <div class="card-body">
              <div class="text-muted small">Umsatz (Bar, gesamt)</div>
              <div class="display-6 text-sia">{{ eur(data.total) }}</div>
            </div>
          </div>
        </div>
        <div class="col-12 col-sm-6">
          <div class="card h-100">
            <div class="card-body">
              <div class="text-muted small">Bestellungen</div>
              <div class="display-6">{{ data.order_count }}</div>
            </div>
          </div>
        </div>
      </div>

      <!-- Revenue by day -->
      <div class="card mb-3">
        <div class="card-header fw-semibold">Umsatz pro Tag</div>
        <div class="card-body">
          <p v-if="!byDay.length" class="text-muted small mb-0">
            Keine Bestellungen im Zeitraum.
          </p>
          <div v-else>
            <div v-for="d in byDay" :key="d.day" class="mb-2">
              <div class="d-flex justify-content-between small">
                <span class="text-muted">{{ fmtDay(d.day) }} · {{ d.count }} Best.</span>
                <strong>{{ eur(d.total) }}</strong>
              </div>
              <div class="progress" style="height: 0.6rem">
                <div
                  class="progress-bar"
                  role="progressbar"
                  :style="{
                    width: (Number(d.total) / maxDayTotal) * 100 + '%',
                    backgroundColor: 'var(--sia-accent)',
                  }"
                  :aria-valuenow="Number(d.total)"
                  :aria-valuemin="0"
                  :aria-valuemax="maxDayTotal"
                ></div>
              </div>
            </div>
          </div>
        </div>
      </div>

      <!-- Top products -->
      <div class="card">
        <div class="card-header fw-semibold">Top-Produkte</div>
        <div class="card-body">
          <p v-if="!topProducts.length" class="text-muted small mb-0">Keine Produkte.</p>
          <div v-else class="table-responsive">
            <table class="table table-sm align-middle mb-0">
              <thead>
                <tr>
                  <th>Produkt</th>
                  <th class="text-end">Menge</th>
                  <th class="text-end">Umsatz</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="(p, i) in topProducts" :key="p.product_id ?? `label-${i}`">
                  <td>{{ p.label }}</td>
                  <td class="text-end">{{ p.quantity }}</td>
                  <td class="text-end">{{ eur(p.total) }}</td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>
