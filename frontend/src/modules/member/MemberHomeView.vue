<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from "vue";

import api from "@/api/client";
import BaseCard from "@/components/BaseCard.vue";
import ConfirmPaymentsPanel from "@/modules/member/ConfirmPaymentsPanel.vue";
import MemberPayPanel from "@/modules/member/MemberPayPanel.vue";
import MemberStatsPanel from "@/modules/member/MemberStatsPanel.vue";
import MemberTotpPanel from "@/modules/member/MemberTotpPanel.vue";

interface Entry {
  id: string;
  price_tier: string;
  quantity: number;
  amount: string;
  product: string | null;
  created_at: string;
  settled_at: string | null;
  is_reversal: boolean;
  is_reversed: boolean;
}

const total = ref(0);
const count = ref(0);
const entries = ref<Entry[]>([]);
const loading = ref(true);
const busy = ref(false);

// Live sync: the pay panel refreshes right after every stroke / undo.
const payPanel = ref<InstanceType<typeof MemberPayPanel> | null>(null);

const tierLabel: Record<string, string> = {
  tier_1: "Bier / Softdrinks",
  tier_2: "Longdrinks / Spirituosen / Shots / Säfte",
};

async function load() {
  loading.value = true;
  try {
    const { data } = await api.get<{ total: string; count: number; entries: Entry[] }>(
      "/members/me/tally/",
    );
    total.value = Number(data.total);
    count.value = data.count;
    entries.value = data.entries;
  } finally {
    loading.value = false;
  }
}
onMounted(load);

// --- 15s undo of the member's last stroke ---
const UNDO_MS = 15000;
const lastEntry = ref<{ id: string; until: number } | null>(null);
const now = ref(Date.now());
let ticker: ReturnType<typeof setInterval> | null = null;

const undoSecondsLeft = computed(() => {
  if (!lastEntry.value) return 0;
  return Math.max(0, Math.ceil((lastEntry.value.until - now.value) / 1000));
});

function startTicker() {
  if (ticker) return;
  ticker = setInterval(() => {
    now.value = Date.now();
    if (lastEntry.value && now.value >= lastEntry.value.until) {
      lastEntry.value = null;
      stopTicker();
    }
  }, 500);
}
function stopTicker() {
  if (ticker) {
    clearInterval(ticker);
    ticker = null;
  }
}
onUnmounted(stopTicker);

async function addStroke(tier: "tier_1" | "tier_2") {
  busy.value = true;
  try {
    const { data } = await api.post<{ id: string }>("/members/me/tally/", {
      price_tier: tier,
      quantity: 1,
    });
    lastEntry.value = { id: data.id, until: Date.now() + UNDO_MS };
    now.value = Date.now();
    startTicker();
    await load();
    await payPanel.value?.refresh();
  } finally {
    busy.value = false;
  }
}

async function undoLast() {
  if (!lastEntry.value) return;
  const id = lastEntry.value.id;
  busy.value = true;
  try {
    await api.post(`/members/me/tally/${id}/undo/`);
  } catch {
    // window likely expired server-side — just clear it
  } finally {
    lastEntry.value = null;
    stopTicker();
    await load();
    await payPanel.value?.refresh();
    busy.value = false;
  }
}

function eur(n: number) {
  return n.toFixed(2).replace(".", ",") + " €";
}
function fmtDate(s: string) {
  return new Date(s).toLocaleString("de-DE", { dateStyle: "short", timeStyle: "short" });
}
</script>

<template>
  <div>
    <h1 class="h3 mb-3">Meine Strichliste</h1>

    <div class="row g-3">
      <div class="col-12 col-md-5">
        <BaseCard title="Aktueller Stand">
          <div class="display-6">{{ eur(total) }}</div>
          <p class="text-muted small mb-0">{{ count }} Striche offen</p>
        </BaseCard>
      </div>

      <div class="col-12 col-md-7">
        <BaseCard title="Strich hinzufügen">
          <div class="d-grid gap-2">
            <button class="sia-stroke-btn" type="button" :disabled="busy" @click="addStroke('tier_1')">
              <span class="sia-stroke-btn__price">1 €</span>
              <span class="small">{{ tierLabel.tier_1 }}</span>
            </button>
            <button class="sia-stroke-btn" type="button" :disabled="busy" @click="addStroke('tier_2')">
              <span class="sia-stroke-btn__price">2 €</span>
              <span class="small">{{ tierLabel.tier_2 }}</span>
            </button>
          </div>
          <div v-if="undoSecondsLeft > 0" class="mt-2">
            <button
              class="btn btn-sm btn-outline-danger w-100"
              type="button"
              :disabled="busy"
              @click="undoLast"
            >
              Letzten Strich rückgängig ({{ undoSecondsLeft }} s)
            </button>
          </div>
        </BaseCard>
      </div>

      <div class="col-12">
        <BaseCard title="Verlauf">
          <p v-if="loading" class="text-muted small mb-0">Lädt …</p>
          <p v-else-if="!entries.length" class="text-muted small mb-0">Noch keine Striche.</p>
          <ul v-else class="list-unstyled mb-0">
            <li
              v-for="e in entries"
              :key="e.id"
              class="d-flex justify-content-between border-bottom py-2"
            >
              <span>
                <span v-if="e.is_reversal" class="badge bg-danger-subtle text-danger me-2">Storno</span>
                <span v-else class="badge bg-secondary me-2">{{ e.price_tier === "tier_1" ? "1 €" : "2 €" }}</span>
                <span class="small text-muted" :class="{ 'text-decoration-line-through': e.is_reversed }">
                  {{ tierLabel[e.price_tier] }}
                </span>
                <span
                  v-if="e.settled_at"
                  class="badge bg-success-subtle text-success ms-2"
                  :title="`beglichen am ${fmtDate(e.settled_at)}`"
                >
                  ✓ beglichen {{ fmtDate(e.settled_at) }}
                </span>
              </span>
              <span class="text-nowrap">
                <span class="me-3 text-muted small">{{ fmtDate(e.created_at) }}</span>
                <strong :class="{ 'text-muted': e.is_reversed }">{{ eur(Number(e.amount)) }}</strong>
              </span>
            </li>
          </ul>
        </BaseCard>
      </div>

      <div class="col-12 col-md-6">
        <MemberPayPanel ref="payPanel" :undo-seconds-left="undoSecondsLeft" />
      </div>
      <div class="col-12 col-md-6">
        <ConfirmPaymentsPanel />
      </div>
      <div class="col-12">
        <MemberStatsPanel />
      </div>
      <div class="col-12">
        <MemberTotpPanel />
      </div>
    </div>
  </div>
</template>
