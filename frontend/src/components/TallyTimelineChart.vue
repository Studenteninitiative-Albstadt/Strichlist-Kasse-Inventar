<script setup lang="ts">
import { computed, onMounted, ref, watch } from "vue";

import api from "@/api/client";

/**
 * Reusable consumption timeline: stacked bars per drink over time, with a
 * range dropdown (24h / 7d / 30d / gesamt) and a color legend.
 *
 * Feed it any endpoint that speaks the timeline contract
 * (`/members/me/tally/timeline/` or `/members/<id>/tally/timeline/`).
 */
const props = defineProps<{ endpoint: string; title?: string }>();

type Range = "24h" | "7d" | "30d" | "all";
interface TimelinePoint {
  t: string;
  counts: Record<string, number>;
  total: number;
}
interface Timeline {
  range: Range;
  bucket: "hour" | "day";
  drinks: string[];
  points: TimelinePoint[];
}

const timeline = ref<Timeline | null>(null);
const range = ref<Range>("7d");
const loading = ref(false);
const failed = ref(false);

const rangeOptions: { id: Range; label: string }[] = [
  { id: "24h", label: "Letzte 24 h" },
  { id: "7d", label: "Letzte 7 Tage" },
  { id: "30d", label: "Letzte 30 Tage" },
  { id: "all", label: "Gesamt" },
];

const PALETTE = [
  "var(--sia-accent)",
  "#4c7fe0",
  "#3fa66a",
  "#e0a63f",
  "#8e5fd6",
  "#5fb8d6",
  "#d65f5f",
  "#7d8a3f",
];
function drinkColor(name: string): string {
  const i = timeline.value?.drinks.indexOf(name) ?? 0;
  return PALETTE[i % PALETTE.length];
}

async function load() {
  loading.value = true;
  failed.value = false;
  try {
    const { data } = await api.get<Timeline>(props.endpoint, {
      params: { range: range.value },
    });
    timeline.value = data;
  } catch {
    failed.value = true;
    timeline.value = null;
  } finally {
    loading.value = false;
  }
}
onMounted(load);
watch(() => props.endpoint, load);

defineExpose({ reload: load });

const maxBucket = computed(() =>
  Math.max(1, ...(timeline.value?.points.map((p) => p.total) ?? [1])),
);

function bucketLabel(iso: string): string {
  const d = new Date(iso);
  return timeline.value?.bucket === "hour"
    ? d.toLocaleTimeString("de-DE", { hour: "2-digit" }) + "h"
    : d.toLocaleDateString("de-DE", { day: "2-digit", month: "2-digit" });
}
function bucketTitle(p: TimelinePoint): string {
  const parts = Object.entries(p.counts).map(([k, v]) => `${k}: ${v}×`);
  return `${bucketLabel(p.t)} — ${parts.join(" · ")}`;
}
</script>

<template>
  <div class="card">
    <div
      class="card-header fw-semibold d-flex flex-wrap justify-content-between align-items-center gap-2"
    >
      <span>{{ props.title ?? "Verlauf" }}</span>
      <select
        v-model="range"
        class="form-select form-select-sm"
        style="width: auto"
        @change="load"
      >
        <option v-for="r in rangeOptions" :key="r.id" :value="r.id">{{ r.label }}</option>
      </select>
    </div>
    <div class="card-body">
      <p v-if="loading && !timeline" class="text-muted small mb-0">Lädt …</p>
      <p v-else-if="failed" class="text-muted small mb-0">Verlauf nicht verfügbar.</p>
      <p v-else-if="!timeline || !timeline.points.length" class="text-muted small mb-0">
        Keine Striche im Zeitraum.
      </p>
      <template v-else>
        <div class="sia-chart" style="height: 9rem">
          <div
            v-for="p in timeline.points"
            :key="p.t"
            class="sia-chart__col"
            :title="bucketTitle(p)"
          >
            <span class="sia-chart__value">{{ p.total }}</span>
            <div
              class="d-flex flex-column-reverse w-100 justify-content-start"
              :style="{ height: `${(p.total / maxBucket) * 100}%`, minHeight: '2px' }"
            >
              <div
                v-for="d in timeline.drinks"
                :key="d"
                :style="{
                  height: `${((p.counts[d] ?? 0) / p.total) * 100}%`,
                  backgroundColor: drinkColor(d),
                  width: '70%',
                  margin: '0 auto',
                }"
              ></div>
            </div>
            <span class="sia-chart__label">{{ bucketLabel(p.t) }}</span>
          </div>
        </div>
        <!-- Legend below the graph -->
        <div class="d-flex flex-wrap gap-3 mt-2 small">
          <span v-for="d in timeline.drinks" :key="d" class="text-nowrap">
            <span
              class="d-inline-block rounded me-1"
              :style="{ width: '0.7rem', height: '0.7rem', backgroundColor: drinkColor(d) }"
            ></span>
            {{ d }}
          </span>
        </div>
      </template>
    </div>
  </div>
</template>
