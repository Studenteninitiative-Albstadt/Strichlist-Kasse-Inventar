<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from "vue";

import api from "@/api/client";
import BaseCard from "@/components/BaseCard.vue";

interface BarOrder {
  id: string;
  staff: string;
  state: string;
  total: string;
  submitted_at: string;
  line_count: number;
  can_void: boolean;
  edit_deadline: string | null;
}

interface OrderLine {
  label: string;
  quantity: number;
  unit_price: string;
  line_total: string;
  is_wildcard: boolean;
}

const orders = ref<BarOrder[]>([]);
const expandedId = ref<string | null>(null);
const lineCache = ref<Record<string, OrderLine[]>>({});
const loadingLines = ref<string | null>(null);
const loading = ref(true);
const voidingId = ref<string | null>(null);
const message = ref("");
const messageType = ref<"success" | "danger">("success");

// Re-renders the countdown every second.
const now = ref(Date.now());
let ticker: ReturnType<typeof setInterval> | null = null;

async function load() {
  loading.value = true;
  try {
    const { data } = await api.get<BarOrder[]>("/bar/orders/", { params: { mine: 1 } });
    orders.value = [...data].sort(
      (a, b) => new Date(b.submitted_at).getTime() - new Date(a.submitted_at).getTime(),
    );
  } finally {
    loading.value = false;
  }
}

onMounted(() => {
  load();
  ticker = setInterval(() => {
    now.value = Date.now();
  }, 1000);
});
onBeforeUnmount(() => {
  if (ticker) clearInterval(ticker);
});

/** Seconds left until the edit deadline (>= 0), or null if no deadline. */
function secondsLeft(o: BarOrder): number | null {
  if (!o.edit_deadline) return null;
  const diff = new Date(o.edit_deadline).getTime() - now.value;
  return Math.max(0, Math.ceil(diff / 1000));
}

/** A row is still voidable client-side while the backend flag is set and time remains. */
function canVoidNow(o: BarOrder): boolean {
  if (!o.can_void) return false;
  const left = secondsLeft(o);
  return left === null || left > 0;
}

async function voidOrder(o: BarOrder) {
  if (!canVoidNow(o) || voidingId.value) return;
  voidingId.value = o.id;
  message.value = "";
  try {
    await api.post(`/bar/orders/${o.id}/void/`);
    messageType.value = "success";
    message.value = `Bestellung über ${eur(o.total)} storniert.`;
    await load();
  } catch {
    messageType.value = "danger";
    message.value = "Stornieren fehlgeschlagen (Edit-Fenster evtl. abgelaufen).";
    await load();
  } finally {
    voidingId.value = null;
  }
}

async function toggle(o: BarOrder) {
  if (expandedId.value === o.id) {
    expandedId.value = null;
    return;
  }
  expandedId.value = o.id;
  if (!lineCache.value[o.id]) {
    loadingLines.value = o.id;
    try {
      const { data } = await api.get<{ lines: OrderLine[] }>(`/bar/orders/${o.id}/`);
      lineCache.value[o.id] = data.lines;
    } catch {
      lineCache.value[o.id] = [];
    } finally {
      loadingLines.value = null;
    }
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

const hasOrders = computed(() => orders.value.length > 0);
</script>

<template>
  <BaseCard title="Meine letzten Bestellungen">
    <div class="d-flex justify-content-end mb-2">
      <button class="btn btn-link btn-sm p-0 text-decoration-none" type="button" @click="load">
        Aktualisieren
      </button>
    </div>

    <div v-if="message" class="alert py-2 mb-2" :class="`alert-${messageType}`">{{ message }}</div>

    <p v-if="loading" class="text-muted small mb-0">Lädt …</p>
    <p v-else-if="!hasOrders" class="text-muted small mb-0">Noch keine Bestellungen.</p>

    <ul v-else class="list-unstyled mb-0">
      <li v-for="o in orders" :key="o.id" class="border-bottom py-2">
        <div class="d-flex align-items-center justify-content-between">
          <button
            class="btn btn-link text-start text-decoration-none p-0 flex-grow-1 me-2"
            type="button"
            @click="toggle(o)"
          >
            <div class="fw-semibold text-dark">
              <span class="me-1 text-muted">{{ expandedId === o.id ? "▾" : "▸" }}</span>
              {{ eur(o.total) }}
              <span class="badge ms-1" :class="stateClass[o.state] ?? 'bg-light text-dark'">
                {{ stateLabel[o.state] ?? o.state }}
              </span>
            </div>
            <div class="text-muted small">
              {{ fmtTime(o.submitted_at) }} · {{ o.line_count }}
              {{ o.line_count === 1 ? "Position" : "Positionen" }}
            </div>
          </button>

          <div class="text-end">
            <button
              v-if="canVoidNow(o)"
              class="btn btn-sm btn-outline-danger"
              type="button"
              :disabled="voidingId === o.id"
              @click="voidOrder(o)"
            >
              <span v-if="voidingId === o.id">Storniert …</span>
              <span v-else>
                Stornieren
                <span v-if="secondsLeft(o) !== null" class="ms-1 font-monospace">
                  ({{ secondsLeft(o) }}s)
                </span>
              </span>
            </button>
          </div>
        </div>

        <div v-if="expandedId === o.id" class="mt-2 ps-4">
          <p v-if="loadingLines === o.id" class="text-muted small mb-0">Lädt …</p>
          <table v-else class="table table-sm mb-0">
            <tbody>
              <tr v-for="(l, i) in lineCache[o.id] ?? []" :key="i">
                <td class="text-muted" style="width: 2.5rem">{{ l.quantity }}×</td>
                <td>{{ l.label }}</td>
                <td class="text-end">{{ eur(l.line_total) }}</td>
              </tr>
              <tr v-if="(lineCache[o.id] ?? []).length === 0">
                <td class="text-muted small">Keine Positionen.</td>
              </tr>
            </tbody>
          </table>
        </div>
      </li>
    </ul>
  </BaseCard>
</template>
