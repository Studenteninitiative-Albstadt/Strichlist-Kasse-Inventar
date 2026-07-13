<script setup lang="ts">
import { onMounted, ref } from "vue";

import api from "@/api/client";

interface Line {
  id: number;
  raw_description: string;
  gebinde: string;
  quantity: string;
  unit_ek_price: string | null;
  line_total: string;
  kind: string;
  include: boolean;
  matched_item: number | null;
  matched_item_name: string | null;
  new_item_name: string;
  posted: boolean;
  parse_flags: string[];
}
interface ParseMeta {
  ocr_used?: boolean;
  table_found?: boolean;
  warnings?: string[];
}
interface Invoice {
  id: number;
  supplier_name: string;
  invoice_number: string;
  invoice_date: string | null;
  status: string;
  stock_total: string;
  lines: Line[];
  parse_meta: ParseMeta;
}
interface InvoiceListItem {
  id: number;
  supplier_name: string;
  invoice_number: string;
  invoice_date: string | null;
  status: string;
  line_count: number;
}
interface StockItem {
  id: number;
  name: string;
}

const invoices = ref<InvoiceListItem[]>([]);
const current = ref<Invoice | null>(null);
const stockItems = ref<StockItem[]>([]);
const uploading = ref(false);
const confirming = ref(false);
const message = ref("");
const messageType = ref<"success" | "danger">("success");
const fileInput = ref<HTMLInputElement | null>(null);

async function loadList() {
  const { data } = await api.get<InvoiceListItem[]>("/inventory/invoices/");
  invoices.value = data;
}
async function loadStock() {
  const { data } = await api.get<StockItem[]>("/inventory/stock/");
  stockItems.value = data;
}
async function openInvoice(id: number) {
  const { data } = await api.get<Invoice>(`/inventory/invoices/${id}/`);
  current.value = data;
}
onMounted(async () => {
  await Promise.all([loadList(), loadStock()]);
});

async function onFile(e: Event) {
  const input = e.target as HTMLInputElement;
  const f = input.files?.[0];
  if (!f) return;
  uploading.value = true;
  message.value = "";
  try {
    const fd = new FormData();
    fd.append("file", f);
    const { data } = await api.post<Invoice>("/inventory/invoices/", fd);
    current.value = data;
    await loadList();
    setMessage("success", `Geparst: ${data.lines.length} Positionen erkannt.`);
  } catch {
    setMessage("danger", "Upload / Parsing fehlgeschlagen.");
  } finally {
    uploading.value = false;
    if (fileInput.value) fileInput.value.value = "";
  }
}

async function patchLine(line: Line, patch: Partial<Line>) {
  if (!current.value) return;
  const { data } = await api.patch<Line>(
    `/inventory/invoices/${current.value.id}/lines/${line.id}/`,
    patch,
  );
  Object.assign(line, data);
}
function onQty(line: Line, e: Event) {
  patchLine(line, { quantity: (e.target as HTMLInputElement).value.replace(",", ".") });
}
function onEk(line: Line, e: Event) {
  patchLine(line, { unit_ek_price: (e.target as HTMLInputElement).value.replace(",", ".") });
}
function onMatch(line: Line, e: Event) {
  const v = (e.target as HTMLSelectElement).value;
  patchLine(line, { matched_item: v ? Number(v) : null });
}

async function confirmInvoice() {
  if (!current.value) return;
  confirming.value = true;
  message.value = "";
  try {
    const { data } = await api.post<{ posted: number }>(
      `/inventory/invoices/${current.value.id}/confirm/`,
    );
    setMessage("success", `Bestätigt — ${data.posted} Positionen in den Bestand gebucht.`);
    await openInvoice(current.value.id);
    await Promise.all([loadList(), loadStock()]);
  } catch {
    setMessage("danger", "Bestätigen fehlgeschlagen.");
  } finally {
    confirming.value = false;
  }
}

function setMessage(type: "success" | "danger", text: string) {
  messageType.value = type;
  message.value = text;
}
function eur(v: string | null) {
  return v === null ? "—" : Number(v).toFixed(2).replace(".", ",") + " €";
}

const kindLabel: Record<string, string> = {
  stock: "Bestand",
  fee: "Gebühr",
  meta: "Info",
  free: "Gratis",
  deposit: "Pfand",
};
const kindClass: Record<string, string> = {
  stock: "bg-primary",
  fee: "bg-secondary",
  meta: "bg-light text-dark",
  free: "bg-success",
  deposit: "bg-warning text-dark",
};

// Parser plausibility flags -> human-readable review hints.
const flagLabel: Record<string, string> = {
  sum_mismatch: "Menge × EK ergibt nicht die Zeilensumme — bitte Zahlen prüfen",
  no_price: "Kein Preis erkannt",
  moved_words: "Spalten wurden automatisch korrigiert — bitte kurz gegenprüfen",
  merged_continuation: "Mehrzeilige Position zusammengeführt",
};
function flagText(l: Line): string {
  return (l.parse_flags ?? []).map((f) => flagLabel[f] ?? f).join(" · ");
}
function isWarning(l: Line): boolean {
  return (l.parse_flags ?? []).some((f) => f === "sum_mismatch" || f === "no_price");
}
</script>

<template>
  <div>
    <div class="d-flex justify-content-between align-items-center mb-3">
      <h2 class="h5 mb-0">Rechnungen</h2>
      <div>
        <input
          ref="fileInput"
          type="file"
          accept="application/pdf"
          class="d-none"
          @change="onFile"
        />
        <button
          class="btn btn-primary btn-sm"
          type="button"
          :disabled="uploading"
          @click="fileInput?.click()"
        >
          {{ uploading ? "Lädt hoch …" : "+ Rechnung (PDF) hochladen" }}
        </button>
      </div>
    </div>

    <div v-if="message" class="alert py-2" :class="`alert-${messageType}`">{{ message }}</div>

    <div class="row g-3">
      <!-- Invoice list -->
      <div class="col-12 col-lg-3">
        <div class="list-group">
          <button
            v-for="inv in invoices"
            :key="inv.id"
            type="button"
            class="list-group-item list-group-item-action"
            :class="{ active: current?.id === inv.id }"
            @click="openInvoice(inv.id)"
          >
            <div class="fw-semibold small">{{ inv.supplier_name || "Rechnung" }}</div>
            <div class="small">
              Nr {{ inv.invoice_number || "—" }} · {{ inv.invoice_date || "?" }}
              <span class="badge bg-light text-dark ms-1">{{ inv.status }}</span>
            </div>
          </button>
          <p v-if="!invoices.length" class="text-muted small mb-0">Noch keine Rechnungen.</p>
        </div>
      </div>

      <!-- Review panel -->
      <div class="col-12 col-lg-9">
        <div v-if="!current" class="text-muted">
          Rechnung links wählen oder eine neue hochladen.
        </div>
        <div v-else>
          <div class="d-flex flex-wrap justify-content-between align-items-center mb-2">
            <div>
              <strong>{{ current.supplier_name }}</strong> · Nr {{ current.invoice_number }} ·
              {{ current.invoice_date }}
              <span class="badge bg-light text-dark">{{ current.status }}</span>
              <span v-if="current.parse_meta?.ocr_used" class="badge bg-info text-dark ms-1">
                OCR (Scan)
              </span>
            </div>
            <div class="small text-muted">
              Summe Bestand (übernommen): <strong>{{ eur(current.stock_total) }}</strong>
            </div>
          </div>

          <div
            v-if="current.parse_meta?.warnings?.length || current.parse_meta?.table_found === false"
            class="alert alert-warning py-2 small"
          >
            <div v-for="(w, i) in current.parse_meta?.warnings ?? []" :key="i">{{ w }}</div>
          </div>

          <div class="table-responsive">
            <table class="table table-sm align-middle">
              <thead>
                <tr>
                  <th style="width: 2.5rem">✓</th>
                  <th>Art</th>
                  <th>Position</th>
                  <th class="text-end">Menge</th>
                  <th class="text-end">EK/Einh.</th>
                  <th class="text-end">Summe</th>
                  <th style="min-width: 12rem">Lagerartikel</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="l in current.lines" :key="l.id" :class="{ 'opacity-50': !l.include }">
                  <td>
                    <input
                      type="checkbox"
                      class="form-check-input"
                      :checked="l.include"
                      :disabled="l.posted || current.status === 'confirmed'"
                      @change="patchLine(l, { include: ($event.target as HTMLInputElement).checked })"
                    />
                  </td>
                  <td>
                    <span class="badge" :class="kindClass[l.kind]">{{ kindLabel[l.kind] }}</span>
                  </td>
                  <td>
                    <div class="small">
                      {{ l.raw_description }}
                      <span
                        v-if="l.parse_flags?.length"
                        class="badge ms-1"
                        :class="isWarning(l) ? 'bg-warning text-dark' : 'bg-light text-muted'"
                        :title="flagText(l)"
                        >⚠</span
                      >
                    </div>
                    <div class="text-muted" style="font-size: 0.72rem">{{ l.gebinde }}</div>
                    <div v-if="isWarning(l)" class="text-warning-emphasis" style="font-size: 0.72rem">
                      {{ flagText(l) }}
                    </div>
                  </td>
                  <td class="text-end" style="width: 6rem">
                    <input
                      class="form-control form-control-sm text-end"
                      :value="Number(l.quantity)"
                      :disabled="l.posted || current.status === 'confirmed'"
                      @change="onQty(l, $event)"
                    />
                  </td>
                  <td class="text-end" style="width: 7rem">
                    <input
                      class="form-control form-control-sm text-end"
                      :value="l.unit_ek_price ?? ''"
                      :disabled="l.posted || current.status === 'confirmed'"
                      @change="onEk(l, $event)"
                    />
                  </td>
                  <td class="text-end">{{ eur(l.line_total) }}</td>
                  <td>
                    <select
                      class="form-select form-select-sm"
                      :value="l.matched_item ?? ''"
                      :disabled="l.posted || current.status === 'confirmed'"
                      @change="onMatch(l, $event)"
                    >
                      <option value="">＋ Neu anlegen ({{ l.raw_description.slice(0, 18) }})</option>
                      <option v-for="s in stockItems" :key="s.id" :value="s.id">{{ s.name }}</option>
                    </select>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>

          <div class="d-flex justify-content-end">
            <button
              class="btn btn-primary"
              type="button"
              :disabled="confirming || current.status === 'confirmed'"
              @click="confirmInvoice"
            >
              {{
                current.status === "confirmed"
                  ? "Bereits bestätigt"
                  : confirming
                    ? "Bucht …"
                    : "Bestätigen & in Bestand buchen"
              }}
            </button>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>
