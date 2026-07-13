<script setup lang="ts">
import { computed, onMounted, ref } from "vue";

import api from "@/api/client";
import BaseCard from "@/components/BaseCard.vue";
import TallyTimelineChart from "@/components/TallyTimelineChart.vue";

interface TierBucket {
  price_tier: string;
  total: string;
  count: number;
}
interface DayBucket {
  day: string;
  total: string;
  count: number;
}
interface MemberStats {
  total: string;
  count: number;
  by_tier: TierBucket[];
  by_day: DayBucket[];
}

const stats = ref<MemberStats | null>(null);
const loading = ref(true);
const failed = ref(false);

async function load() {
  loading.value = true;
  failed.value = false;
  try {
    const { data } = await api.get<MemberStats>("/analytics/me/");
    stats.value = data;
  } catch {
    failed.value = true;
  } finally {
    loading.value = false;
  }
}
onMounted(load);

const tierLabel: Record<string, string> = {
  tier_1: "1 €",
  tier_2: "2 €",
};

function eur(v: string | number) {
  return Number(v).toFixed(2).replace(".", ",") + " €";
}
const tiers = computed(() => stats.value?.by_tier ?? []);
const maxTierCount = computed(() => Math.max(1, ...tiers.value.map((t) => t.count)));
</script>

<template>
  <BaseCard title="Meine Statistik (nur zum Spaß)">
    <p v-if="loading" class="text-muted small mb-0">Lädt …</p>
    <p v-else-if="failed" class="text-muted small mb-0">Statistik nicht verfügbar.</p>
    <p v-else-if="!stats || !stats.count" class="text-muted small mb-0">
      Noch keine Striche gesammelt.
    </p>
    <div v-else>
      <!-- Totals -->
      <div class="row text-center g-2 mb-3">
        <div class="col-6">
          <div class="border rounded py-2">
            <div class="h4 mb-0">{{ eur(stats.total) }}</div>
            <div class="text-muted small">gesamt</div>
          </div>
        </div>
        <div class="col-6">
          <div class="border rounded py-2">
            <div class="h4 mb-0">{{ stats.count }}</div>
            <div class="text-muted small">Striche</div>
          </div>
        </div>
      </div>

      <!-- Split by tier -->
      <div class="mb-3">
        <div class="fw-semibold small mb-2">Aufteilung nach Preis</div>
        <div v-for="t in tiers" :key="t.price_tier" class="mb-2">
          <div class="d-flex justify-content-between small">
            <span>
              <span class="badge bg-secondary me-1">{{ tierLabel[t.price_tier] ?? t.price_tier }}</span>
              {{ t.count }} Striche
            </span>
            <strong>{{ eur(t.total) }}</strong>
          </div>
          <div class="progress" style="height: 0.5rem">
            <div
              class="progress-bar"
              role="progressbar"
              :style="{
                width: (t.count / maxTierCount) * 100 + '%',
                backgroundColor: 'var(--sia-accent)',
              }"
              :aria-valuenow="t.count"
              :aria-valuemin="0"
              :aria-valuemax="maxTierCount"
            ></div>
          </div>
        </div>
      </div>

      <!-- Consumption timeline (shared component: range dropdown + legend) -->
      <TallyTimelineChart endpoint="/members/me/tally/timeline/" title="Striche im Zeitverlauf" />
    </div>
  </BaseCard>
</template>
