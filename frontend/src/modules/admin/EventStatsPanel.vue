<script setup lang="ts">
import { computed, onMounted, ref } from "vue";

import api from "@/api/client";

const props = defineProps<{ eventId: number }>();

interface HourPoint {
  hour: string;
  bar: string;
  tally: string;
}
interface DrinkRow {
  name: string;
  bar_qty: number;
  tally_qty: number;
}
interface EventStats {
  event: { id: number; name: string; date: string; state: string };
  window: { from: string; to: string };
  bar: { total: string; orders: number };
  tally: { total: string; strokes: number };
  hourly: HourPoint[];
  drinks: DrinkRow[];
}

const stats = ref<EventStats | null>(null);
const loading = ref(true);
const failed = ref(false);

type DrinkFilter = "all" | "bar" | "tally";
const drinkFilter = ref<DrinkFilter>("all");

async function load() {
  loading.value = true;
  failed.value = false;
  try {
    const { data } = await api.get<EventStats>(`/analytics/events/${props.eventId}/`);
    stats.value = data;
  } catch {
    failed.value = true;
  } finally {
    loading.value = false;
  }
}
onMounted(load);

function eur(v: string | number) {
  return Number(v).toFixed(2).replace(".", ",") + " €";
}
function hourLabel(iso: string) {
  return new Date(iso).toLocaleTimeString("de-DE", { hour: "2-digit" }) + "h";
}
function windowLabel(s: EventStats) {
  const f = new Date(s.window.from);
  const t = new Date(s.window.to);
  const fmt = (d: Date) =>
    d.toLocaleString("de-DE", { dateStyle: "short", timeStyle: "short" });
  return `${fmt(f)} – ${fmt(t)}`;
}

const maxHour = computed(() =>
  Math.max(
    1,
    ...(stats.value?.hourly.map((h) => Math.max(Number(h.bar), Number(h.tally))) ?? [1]),
  ),
);

function drinkValue(d: DrinkRow): number {
  if (drinkFilter.value === "bar") return d.bar_qty;
  if (drinkFilter.value === "tally") return d.tally_qty;
  return d.bar_qty + d.tally_qty;
}
const visibleDrinks = computed(() =>
  (stats.value?.drinks ?? [])
    .filter((d) => drinkValue(d) > 0)
    .sort((a, b) => drinkValue(b) - drinkValue(a))
    .slice(0, 12),
);
const maxDrink = computed(() =>
  Math.max(1, ...visibleDrinks.value.map((d) => drinkValue(d))),
);
</script>

<template>
  <div class="border rounded p-3 bg-body-tertiary">
    <p v-if="loading" class="text-muted small mb-0">Lädt Auswertung …</p>
    <p v-else-if="failed || !stats" class="text-muted small mb-0">
      Auswertung nicht verfügbar.
    </p>

    <template v-else>
      <p class="small text-muted mb-3">Zeitfenster: {{ windowLabel(stats) }}</p>

      <!-- Totals: bar vs. tally -->
      <div class="row g-3 mb-3">
        <div class="col-6">
          <div class="sia-kpi">
            <span class="sia-kpi__label">Bar (Kunden)</span>
            <span class="sia-kpi__value">{{ eur(stats.bar.total) }}</span>
            <span class="sia-kpi__hint">{{ stats.bar.orders }} Bestellungen</span>
          </div>
        </div>
        <div class="col-6">
          <div class="sia-kpi">
            <span class="sia-kpi__label">Strichliste (Mitglieder)</span>
            <span class="sia-kpi__value">{{ eur(stats.tally.total) }}</span>
            <span class="sia-kpi__hint">{{ stats.tally.strokes }} Striche</span>
          </div>
        </div>
      </div>

      <!-- Hourly timeline: peak hours -->
      <div class="mb-3">
        <div class="d-flex justify-content-between align-items-center mb-2">
          <span class="fw-semibold small">Verlauf (pro Stunde)</span>
          <span class="small text-muted">
            <span class="sia-legend-dot sia-legend-dot--bar"></span> Bar
            <span class="sia-legend-dot sia-legend-dot--tally ms-2"></span> Strichliste
          </span>
        </div>
        <p v-if="!stats.hourly.length" class="text-muted small mb-0">
          Keine Buchungen im Zeitfenster.
        </p>
        <div v-else class="sia-chart" style="height: 9rem">
          <div
            v-for="h in stats.hourly"
            :key="h.hour"
            class="sia-chart__col"
            :title="`${hourLabel(h.hour)}: Bar ${eur(h.bar)} · Strichliste ${eur(h.tally)}`"
          >
            <div class="d-flex align-items-end gap-1 w-100 h-100 justify-content-center">
              <div
                class="sia-chart__bar"
                style="width: 38%"
                :style="{ height: `${(Number(h.bar) / maxHour) * 100}%` }"
              ></div>
              <div
                class="sia-chart__bar sia-chart__bar--muted"
                style="width: 38%"
                :style="{ height: `${(Number(h.tally) / maxHour) * 100}%` }"
              ></div>
            </div>
            <span class="sia-chart__label">{{ hourLabel(h.hour) }}</span>
          </div>
        </div>
      </div>

      <!-- Drinks ranking -->
      <div>
        <div class="d-flex justify-content-between align-items-center mb-2">
          <span class="fw-semibold small">Getränke</span>
          <select
            v-model="drinkFilter"
            class="form-select form-select-sm"
            style="width: auto"
          >
            <option value="all">Alle</option>
            <option value="bar">Nur Kunden (Bar)</option>
            <option value="tally">Nur Mitglieder (Strichliste)</option>
          </select>
        </div>
        <p v-if="!visibleDrinks.length" class="text-muted small mb-0">
          Keine Getränke im gewählten Filter.
        </p>
        <ul v-else class="list-unstyled mb-0">
          <li v-for="d in visibleDrinks" :key="d.name" class="mb-2">
            <div class="d-flex justify-content-between small">
              <span class="text-truncate me-2">{{ d.name }}</span>
              <span class="text-nowrap text-muted">
                {{ drinkValue(d) }}×
                <template v-if="drinkFilter === 'all'">
                  ({{ d.bar_qty }} Bar · {{ d.tally_qty }} Striche)
                </template>
              </span>
            </div>
            <div class="progress" style="height: 0.45rem">
              <div
                class="progress-bar"
                :style="{
                  width: (drinkValue(d) / maxDrink) * 100 + '%',
                  backgroundColor: 'var(--sia-accent)',
                }"
              ></div>
            </div>
          </li>
        </ul>
      </div>
    </template>
  </div>
</template>

<style scoped>
.sia-legend-dot {
  display: inline-block;
  width: 0.65rem;
  height: 0.65rem;
  border-radius: 2px;
  vertical-align: baseline;
}
.sia-legend-dot--bar {
  background: var(--sia-accent);
}
.sia-legend-dot--tally {
  background: var(--bs-secondary-color);
}
</style>
