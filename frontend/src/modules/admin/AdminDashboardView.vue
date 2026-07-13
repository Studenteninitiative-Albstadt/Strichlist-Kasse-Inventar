<script setup lang="ts">
import { computed, onMounted, ref } from "vue";

import api from "@/api/client";

interface DayRevenue {
  day: string;
  total: string;
}
interface PendingRequest {
  id: string;
  member: string;
  amount: string;
  requested_at: string;
}
interface LowStockItem {
  id: number;
  name: string;
  balance: string;
  unit: string;
}
interface LastPayment {
  id: string;
  amount: string;
  provider: string;
  confirmed_by: string | null;
  created_at: string;
}
interface Dashboard {
  revenue_today: string;
  revenue_week: string;
  revenue_by_day: DayRevenue[];
  orders_today: number;
  open_tally_total: string;
  open_tally_members: number;
  pending_requests: PendingRequest[];
  stock_value: string;
  low_stock: LowStockItem[];
  last_payments: LastPayment[];
}

const data = ref<Dashboard | null>(null);
const loading = ref(true);

async function load() {
  loading.value = true;
  try {
    const res = await api.get<Dashboard>("/analytics/dashboard/");
    data.value = res.data;
  } finally {
    loading.value = false;
  }
}
onMounted(load);

const maxDay = computed(() =>
  Math.max(1, ...(data.value?.revenue_by_day.map((d) => Number(d.total)) ?? [1])),
);

function eur(v: string | number) {
  return Number(v).toFixed(2).replace(".", ",") + " €";
}
function weekday(s: string) {
  return new Date(s + "T00:00:00").toLocaleDateString("de-DE", { weekday: "short" });
}
function fmtDateTime(s: string) {
  return new Date(s).toLocaleString("de-DE", { dateStyle: "short", timeStyle: "short" });
}
function age(s: string) {
  const mins = Math.floor((Date.now() - new Date(s).getTime()) / 60000);
  if (mins < 60) return `${mins} min`;
  const h = Math.floor(mins / 60);
  return h < 24 ? `${h} h` : `${Math.floor(h / 24)} d`;
}
</script>

<template>
  <div>
    <div class="d-flex justify-content-between align-items-center mb-3">
      <h2 class="h5 mb-0">Übersicht</h2>
      <button class="btn btn-outline-secondary btn-sm" type="button" :disabled="loading" @click="load">
        {{ loading ? "Lädt …" : "Aktualisieren" }}
      </button>
    </div>

    <p v-if="loading && !data" class="text-muted small">Lädt …</p>

    <template v-if="data">
      <!-- KPI cards -->
      <div class="row g-3 mb-3">
        <div class="col-6 col-lg-3">
          <div class="sia-kpi">
            <span class="sia-kpi__label">Umsatz heute (Bar)</span>
            <span class="sia-kpi__value">{{ eur(data.revenue_today) }}</span>
            <span class="sia-kpi__hint">{{ data.orders_today }} Bestellungen</span>
          </div>
        </div>
        <div class="col-6 col-lg-3">
          <div class="sia-kpi">
            <span class="sia-kpi__label">Umsatz 7 Tage</span>
            <span class="sia-kpi__value">{{ eur(data.revenue_week) }}</span>
            <span class="sia-kpi__hint">Bar-Kasse gesamt</span>
          </div>
        </div>
        <div class="col-6 col-lg-3">
          <div class="sia-kpi">
            <span class="sia-kpi__label">Offene Strichlisten</span>
            <span class="sia-kpi__value">{{ eur(data.open_tally_total) }}</span>
            <span class="sia-kpi__hint">{{ data.open_tally_members }} Mitglieder</span>
          </div>
        </div>
        <div class="col-6 col-lg-3">
          <div class="sia-kpi">
            <span class="sia-kpi__label">Bestandswert (EK)</span>
            <span class="sia-kpi__value">{{ eur(data.stock_value) }}</span>
            <span class="sia-kpi__hint">Σ Bestand × letzter EK</span>
          </div>
        </div>
      </div>

      <div class="row g-3">
        <!-- 7-day revenue chart -->
        <div class="col-12 col-lg-6">
          <div class="card h-100">
            <div class="card-header fw-semibold">Umsatz — letzte 7 Tage</div>
            <div class="card-body">
              <div class="sia-chart">
                <div v-for="d in data.revenue_by_day" :key="d.day" class="sia-chart__col">
                  <span class="sia-chart__value">{{
                    Number(d.total) > 0 ? eur(d.total) : ""
                  }}</span>
                  <div
                    class="sia-chart__bar"
                    :style="{ height: `${(Number(d.total) / maxDay) * 100}%` }"
                    :title="`${d.day}: ${eur(d.total)}`"
                  ></div>
                  <span class="sia-chart__label">{{ weekday(d.day) }}</span>
                </div>
              </div>
            </div>
          </div>
        </div>

        <!-- Pending four-eyes requests -->
        <div class="col-12 col-lg-6">
          <div class="card h-100">
            <div class="card-header fw-semibold d-flex justify-content-between">
              <span>Offene Zahlungsanfragen (4-Augen)</span>
              <span v-if="data.pending_requests.length" class="badge badge-sia">{{
                data.pending_requests.length
              }}</span>
            </div>
            <div class="card-body py-2">
              <p v-if="!data.pending_requests.length" class="text-muted small my-2">
                Keine offenen Anfragen. 👌
              </p>
              <ul v-else class="list-unstyled mb-0">
                <li
                  v-for="p in data.pending_requests"
                  :key="p.id"
                  class="d-flex justify-content-between border-bottom py-2 small"
                >
                  <span>{{ p.member }}</span>
                  <span class="text-nowrap">
                    <span class="text-muted me-2">seit {{ age(p.requested_at) }}</span>
                    <strong>{{ eur(p.amount) }}</strong>
                  </span>
                </li>
              </ul>
            </div>
          </div>
        </div>

        <!-- Low stock -->
        <div class="col-12 col-lg-6">
          <div class="card h-100">
            <div class="card-header fw-semibold">Niedriger Bestand (≤ 10)</div>
            <div class="card-body py-2">
              <p v-if="!data.low_stock.length" class="text-muted small my-2">
                Alles ausreichend auf Lager.
              </p>
              <ul v-else class="list-unstyled mb-0">
                <li
                  v-for="i in data.low_stock"
                  :key="i.id"
                  class="d-flex justify-content-between border-bottom py-2 small"
                >
                  <span :class="{ 'text-danger fw-semibold': Number(i.balance) <= 0 }">
                    {{ i.name }}
                  </span>
                  <span class="text-nowrap" :class="Number(i.balance) <= 0 ? 'text-danger' : 'text-muted'">
                    {{ Number(i.balance).toLocaleString("de-DE") }} {{ i.unit }}
                  </span>
                </li>
              </ul>
            </div>
          </div>
        </div>

        <!-- Last payments -->
        <div class="col-12 col-lg-6">
          <div class="card h-100">
            <div class="card-header fw-semibold">Letzte Zahlungen</div>
            <div class="card-body py-2">
              <p v-if="!data.last_payments.length" class="text-muted small my-2">
                Noch keine Zahlungen.
              </p>
              <ul v-else class="list-unstyled mb-0">
                <li
                  v-for="p in data.last_payments"
                  :key="p.id"
                  class="d-flex justify-content-between border-bottom py-2 small"
                >
                  <span>
                    {{ p.provider }}
                    <span v-if="p.confirmed_by" class="text-muted">· {{ p.confirmed_by }}</span>
                  </span>
                  <span class="text-nowrap">
                    <span class="text-muted me-2">{{ fmtDateTime(p.created_at) }}</span>
                    <strong>{{ eur(p.amount) }}</strong>
                  </span>
                </li>
              </ul>
            </div>
          </div>
        </div>
      </div>
    </template>
  </div>
</template>
