<script setup lang="ts">
import { computed, onMounted, ref } from "vue";

import api from "@/api/client";

interface StockItem {
  id: number;
  name: string;
  unit: string;
  last_ek_price: string | null;
  balance: string;
  value: string | null;
  container_size_ml: number | null;
  crate_size: number | null;
  serving_size_ml: number | null;
}

const items = ref<StockItem[]>([]);
const loading = ref(true);

async function load() {
  loading.value = true;
  try {
    const { data } = await api.get<StockItem[]>("/inventory/stock/");
    items.value = data;
  } finally {
    loading.value = false;
  }
}
onMounted(load);

/** Smart balance display: bottles + open-bottle %, or crates + loose bottles. */
function formatBalance(i: StockItem): string {
  const b = Number(i.balance);
  if (i.serving_size_ml) {
    const full = Math.floor(b);
    const pct = Math.round((b - full) * 100);
    return pct > 0 ? `${full} Fl. + ${pct}%` : `${full} Fl.`;
  }
  if (i.crate_size && i.crate_size > 0) {
    const crates = Math.floor(b / i.crate_size);
    const loose = Math.round(b - crates * i.crate_size);
    return crates > 0 ? `${crates} Kisten + ${loose} Fl.` : `${loose} Fl.`;
  }
  return `${b}`;
}

async function stocktake(i: StockItem) {
  let target: number;
  if (i.serving_size_ml) {
    const fullRaw = window.prompt(
      `Inventur „${i.name}": volle Flaschen?`,
      String(Math.floor(Number(i.balance))),
    );
    if (fullRaw === null) return;
    const pctRaw = window.prompt("Angebrochene Flasche — Füllstand in % (0–100)?", "0");
    if (pctRaw === null) return;
    const full = Number(fullRaw.replace(",", "."));
    const pct = Number((pctRaw || "0").replace(",", "."));
    if (Number.isNaN(full) || Number.isNaN(pct)) return;
    target = full + pct / 100;
  } else if (i.crate_size && i.crate_size > 0) {
    const cratesRaw = window.prompt(
      `Inventur „${i.name}": volle Kisten? (1 Kiste = ${i.crate_size} Fl.)`,
      "0",
    );
    if (cratesRaw === null) return;
    const looseRaw = window.prompt("Lose Flaschen?", "0");
    if (looseRaw === null) return;
    const crates = Number(cratesRaw.replace(",", "."));
    const loose = Number((looseRaw || "0").replace(",", "."));
    if (Number.isNaN(crates) || Number.isNaN(loose)) return;
    target = crates * i.crate_size + loose;
  } else {
    const raw = window.prompt(`Ist-Bestand für „${i.name}" (Stück):`, i.balance);
    if (raw === null) return;
    const v = Number(raw.replace(",", "."));
    if (Number.isNaN(v)) return;
    target = v;
  }
  await api.post(`/inventory/stock/${i.id}/correct/`, {
    mode: "set",
    value: target,
    note: "Inventur",
  });
  await load();
}

function eur(v: string | number | null) {
  if (v === null) return "—";
  return Number(v).toFixed(2).replace(".", ",") + " €";
}

const totalValue = computed(() =>
  items.value.reduce((s, i) => s + (i.value ? Number(i.value) : 0), 0),
);
</script>

<template>
  <div>
    <div class="d-flex justify-content-between align-items-center mb-2">
      <h2 class="h5 mb-0">Inventar</h2>
      <span class="text-muted small">
        Warenwert gesamt: <strong>{{ eur(totalValue) }}</strong>
      </span>
    </div>

    <p v-if="loading" class="text-muted">Lädt …</p>
    <div v-else class="table-responsive">
      <table class="table table-sm align-middle">
        <thead>
          <tr>
            <th>Artikel</th>
            <th class="text-end">Bestand</th>
            <th>Einheit</th>
            <th class="text-end">Letzter EK</th>
            <th class="text-end">Wert</th>
            <th></th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="i in items" :key="i.id">
            <td>{{ i.name }}</td>
            <td class="text-end" :class="{ 'text-danger': Number(i.balance) < 0 }">
              {{ formatBalance(i) }}
            </td>
            <td>{{ i.unit }}</td>
            <td class="text-end">{{ eur(i.last_ek_price) }}</td>
            <td class="text-end">{{ eur(i.value) }}</td>
            <td class="text-end">
              <button class="btn btn-sm btn-outline-secondary" type="button" @click="stocktake(i)">
                Inventur
              </button>
            </td>
          </tr>
          <tr v-if="!items.length">
            <td colspan="6" class="text-muted">Keine Artikel.</td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
</template>
