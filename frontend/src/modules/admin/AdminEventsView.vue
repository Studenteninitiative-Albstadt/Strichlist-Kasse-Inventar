<script setup lang="ts">
import { computed, onMounted, ref } from "vue";

import api from "@/api/client";
import BaseCard from "@/components/BaseCard.vue";
import EventStatsPanel from "@/modules/admin/EventStatsPanel.vue";

type EventState = "planned" | "running" | "closed";

interface EventItem {
  id: number;
  name: string;
  date: string | null;
  starts_at: string | null;
  ends_at: string | null;
  state: EventState;
  note: string;
  is_active: boolean;
}

interface DrinkGroup {
  id: number;
  name: string;
  products: number[];
}

interface Product {
  id: number;
  name: string;
  category: number;
  role: string;
  is_special: boolean;
  price: string | null;
  image: string | null;
}

const events = ref<EventItem[]>([]);
const products = ref<Product[]>([]);
const loading = ref(true);
const busy = ref(false);
const message = ref("");
const messageType = ref<"success" | "danger">("success");

// --- event form state (create + edit share one form) ---
interface EventForm {
  name: string;
  date: string;
  starts_at: string; // datetime-local
  ends_at: string; // datetime-local
  state: EventState;
  note: string;
}
const blankForm: () => EventForm = () => ({
  name: "",
  date: "",
  starts_at: "",
  ends_at: "",
  state: "planned",
  note: "",
});

/** ISO (API) -> value for <input type="datetime-local"> in local time. */
function isoToLocal(iso: string | null): string {
  if (!iso) return "";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "";
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}
/** datetime-local -> ISO for the API (or null when empty). */
function localToIso(v: string): string | null {
  if (!v) return null;
  const d = new Date(v);
  return Number.isNaN(d.getTime()) ? null : d.toISOString();
}
const editingId = ref<number | null>(null);
const form = ref<EventForm>(blankForm());
const showForm = ref(false);

// --- drink groups (per selected event) ---
const selectedEventId = ref<number | null>(null);
const groups = ref<DrinkGroup[]>([]);
const groupsLoading = ref(false);
const newGroupName = ref("");
const newGroupProducts = ref<number[]>([]);

const stateLabel: Record<EventState, string> = {
  planned: "Geplant",
  running: "Läuft",
  closed: "Abgeschlossen",
};
const stateClass: Record<EventState, string> = {
  planned: "bg-secondary",
  running: "bg-success",
  closed: "bg-light text-dark",
};

const selectedEvent = computed(
  () => events.value.find((e) => e.id === selectedEventId.value) ?? null,
);

function productName(id: number): string {
  return products.value.find((p) => p.id === id)?.name ?? `#${id}`;
}

function setMessage(type: "success" | "danger", text: string) {
  messageType.value = type;
  message.value = text;
}

function fmtDate(s: string | null): string {
  if (!s) return "—";
  const d = new Date(s);
  if (Number.isNaN(d.getTime())) return s;
  return d.toLocaleDateString("de-DE", { dateStyle: "medium" });
}

async function loadEvents() {
  const { data } = await api.get<EventItem[]>("/events/");
  events.value = data;
}
async function loadProducts() {
  const { data } = await api.get<Product[]>("/catalog/products/");
  products.value = data;
}

onMounted(async () => {
  loading.value = true;
  try {
    await Promise.all([loadEvents(), loadProducts()]);
  } catch {
    setMessage("danger", "Laden fehlgeschlagen.");
  } finally {
    loading.value = false;
  }
});

// --- create / edit ---
function startCreate() {
  editingId.value = null;
  form.value = blankForm();
  showForm.value = true;
}
function startEdit(ev: EventItem) {
  editingId.value = ev.id;
  form.value = {
    name: ev.name,
    date: ev.date ?? "",
    starts_at: isoToLocal(ev.starts_at),
    ends_at: isoToLocal(ev.ends_at),
    state: ev.state,
    note: ev.note ?? "",
  };
  showForm.value = true;
}
function cancelForm() {
  showForm.value = false;
  editingId.value = null;
  form.value = blankForm();
}

async function saveEvent() {
  if (!form.value.name.trim()) {
    setMessage("danger", "Name darf nicht leer sein.");
    return;
  }
  busy.value = true;
  message.value = "";
  const payload = {
    name: form.value.name.trim(),
    date: form.value.date || null,
    starts_at: localToIso(form.value.starts_at),
    ends_at: localToIso(form.value.ends_at),
    state: form.value.state,
    note: form.value.note,
  };
  try {
    if (editingId.value === null) {
      await api.post("/events/", payload);
      setMessage("success", "Veranstaltung angelegt.");
    } else {
      await api.patch(`/events/${editingId.value}/`, payload);
      setMessage("success", "Veranstaltung gespeichert.");
    }
    cancelForm();
    await loadEvents();
  } catch {
    setMessage("danger", "Speichern fehlgeschlagen.");
  } finally {
    busy.value = false;
  }
}

async function deleteEvent(ev: EventItem) {
  if (!window.confirm(`Veranstaltung "${ev.name}" wirklich löschen?`)) return;
  busy.value = true;
  message.value = "";
  try {
    await api.delete(`/events/${ev.id}/`);
    if (selectedEventId.value === ev.id) {
      selectedEventId.value = null;
      groups.value = [];
    }
    setMessage("success", "Veranstaltung gelöscht.");
    await loadEvents();
  } catch {
    setMessage("danger", "Löschen fehlgeschlagen.");
  } finally {
    busy.value = false;
  }
}

async function activateEvent(ev: EventItem) {
  busy.value = true;
  message.value = "";
  try {
    await api.post(`/events/${ev.id}/activate/`);
    setMessage("success", `"${ev.name}" ist jetzt aktiv.`);
    await loadEvents();
  } catch {
    setMessage("danger", "Aktivieren fehlgeschlagen.");
  } finally {
    busy.value = false;
  }
}

// --- per-event stats (expandable Auswertung) ---
const statsEventId = ref<number | null>(null);
function toggleStats(ev: EventItem) {
  statsEventId.value = statsEventId.value === ev.id ? null : ev.id;
}

function fmtWindow(ev: EventItem): string {
  if (!ev.starts_at) return fmtDate(ev.date);
  const t = (s: string) =>
    new Date(s).toLocaleTimeString("de-DE", { hour: "2-digit", minute: "2-digit" });
  return `${fmtDate(ev.starts_at)} · ${t(ev.starts_at)}–${ev.ends_at ? t(ev.ends_at) : "offen"}`;
}

// --- drink groups ---
async function selectEvent(ev: EventItem) {
  if (selectedEventId.value === ev.id) {
    selectedEventId.value = null;
    groups.value = [];
    return;
  }
  selectedEventId.value = ev.id;
  newGroupName.value = "";
  newGroupProducts.value = [];
  await loadGroups(ev.id);
}

async function loadGroups(eventId: number) {
  groupsLoading.value = true;
  try {
    const { data } = await api.get<DrinkGroup[]>(`/events/${eventId}/groups/`);
    groups.value = data;
  } catch {
    setMessage("danger", "Getränkegruppen konnten nicht geladen werden.");
  } finally {
    groupsLoading.value = false;
  }
}

async function addGroup() {
  if (selectedEventId.value === null) return;
  if (!newGroupName.value.trim()) {
    setMessage("danger", "Gruppenname darf nicht leer sein.");
    return;
  }
  busy.value = true;
  message.value = "";
  try {
    await api.post(`/events/${selectedEventId.value}/groups/`, {
      name: newGroupName.value.trim(),
      products: newGroupProducts.value,
    });
    newGroupName.value = "";
    newGroupProducts.value = [];
    setMessage("success", "Getränkegruppe angelegt.");
    await loadGroups(selectedEventId.value);
  } catch {
    setMessage("danger", "Anlegen der Gruppe fehlgeschlagen.");
  } finally {
    busy.value = false;
  }
}

async function deleteGroup(g: DrinkGroup) {
  if (selectedEventId.value === null) return;
  if (!window.confirm(`Gruppe "${g.name}" löschen?`)) return;
  busy.value = true;
  message.value = "";
  try {
    await api.delete(`/events/${selectedEventId.value}/groups/${g.id}/`);
    setMessage("success", "Gruppe gelöscht.");
    await loadGroups(selectedEventId.value);
  } catch {
    setMessage("danger", "Löschen der Gruppe fehlgeschlagen.");
  } finally {
    busy.value = false;
  }
}

async function toggleGroupProduct(g: DrinkGroup, productId: number) {
  if (selectedEventId.value === null) return;
  const has = g.products.includes(productId);
  const next = has
    ? g.products.filter((p) => p !== productId)
    : [...g.products, productId];
  busy.value = true;
  message.value = "";
  try {
    const { data } = await api.patch<DrinkGroup>(
      `/events/${selectedEventId.value}/groups/${g.id}/`,
      { products: next },
    );
    Object.assign(g, data);
  } catch {
    setMessage("danger", "Aktualisieren der Gruppe fehlgeschlagen.");
  } finally {
    busy.value = false;
  }
}

function toggleNewGroupProduct(productId: number) {
  const i = newGroupProducts.value.indexOf(productId);
  if (i === -1) newGroupProducts.value.push(productId);
  else newGroupProducts.value.splice(i, 1);
}
</script>

<template>
  <div>
    <div class="d-flex justify-content-between align-items-center mb-3">
      <h2 class="h5 mb-0">Veranstaltungen</h2>
      <button class="btn btn-primary btn-sm" type="button" @click="startCreate">
        + Veranstaltung
      </button>
    </div>

    <div v-if="message" class="alert py-2" :class="`alert-${messageType}`">{{ message }}</div>

    <!-- Create / edit form -->
    <BaseCard v-if="showForm" :title="editingId === null ? 'Neue Veranstaltung' : 'Veranstaltung bearbeiten'" class="mb-3">
      <div class="row g-2">
        <div class="col-12 col-md-6">
          <label class="form-label small mb-1">Name</label>
          <input v-model="form.name" class="form-control form-control-sm" placeholder="Sommerfest" />
        </div>
        <div class="col-6 col-md-3">
          <label class="form-label small mb-1">Datum</label>
          <input v-model="form.date" type="date" class="form-control form-control-sm" />
        </div>
        <div class="col-6 col-md-3">
          <label class="form-label small mb-1">Status</label>
          <select v-model="form.state" class="form-select form-select-sm">
            <option value="planned">Geplant</option>
            <option value="running">Läuft</option>
            <option value="closed">Abgeschlossen</option>
          </select>
        </div>
        <div class="col-12 col-md-6">
          <label class="form-label small mb-1">Beginn</label>
          <input v-model="form.starts_at" type="datetime-local" class="form-control form-control-sm" />
        </div>
        <div class="col-12 col-md-6">
          <label class="form-label small mb-1">Ende</label>
          <input v-model="form.ends_at" type="datetime-local" class="form-control form-control-sm" />
          <div class="form-text" style="font-size: 0.72rem">
            Alles, was im Zeitfenster gebucht wird (Bar + Strichliste), zählt automatisch zur
            Veranstaltung — ohne Beginn/Ende gilt der ganze Tag.
          </div>
        </div>
        <div class="col-12">
          <label class="form-label small mb-1">Notiz</label>
          <textarea v-model="form.note" class="form-control form-control-sm" rows="2"></textarea>
        </div>
      </div>
      <div class="d-flex justify-content-end gap-2 mt-3">
        <button class="btn btn-outline-secondary btn-sm" type="button" :disabled="busy" @click="cancelForm">
          Abbrechen
        </button>
        <button class="btn btn-primary btn-sm" type="button" :disabled="busy" @click="saveEvent">
          {{ busy ? "Speichert …" : "Speichern" }}
        </button>
      </div>
    </BaseCard>

    <!-- Events table -->
    <p v-if="loading" class="text-muted">Lädt …</p>
    <div v-else class="table-responsive">
      <table class="table table-sm align-middle">
        <thead>
          <tr>
            <th>Name</th>
            <th>Datum</th>
            <th>Status</th>
            <th>Aktiv</th>
            <th class="text-end"></th>
          </tr>
        </thead>
        <tbody>
          <template v-for="ev in events" :key="ev.id">
            <tr :class="{ 'table-active': selectedEventId === ev.id }">
              <td class="fw-semibold">{{ ev.name }}</td>
              <td class="small">{{ fmtWindow(ev) }}</td>
              <td><span class="badge" :class="stateClass[ev.state]">{{ stateLabel[ev.state] }}</span></td>
              <td>
                <span v-if="ev.is_active" class="badge bg-primary">Aktiv</span>
                <button
                  v-else
                  class="btn btn-sm btn-outline-primary"
                  type="button"
                  :disabled="busy"
                  @click="activateEvent(ev)"
                >
                  Aktiv setzen
                </button>
              </td>
              <td class="text-end text-nowrap">
                <button
                  class="btn btn-sm me-1"
                  :class="statsEventId === ev.id ? 'btn-primary' : 'btn-outline-secondary'"
                  type="button"
                  @click="toggleStats(ev)"
                >
                  Auswertung
                </button>
                <button
                  class="btn btn-sm btn-outline-secondary me-1"
                  type="button"
                  @click="selectEvent(ev)"
                >
                  {{ selectedEventId === ev.id ? "Gruppen ausblenden" : "Getränkegruppen" }}
                </button>
                <button class="btn btn-sm btn-outline-secondary me-1" type="button" @click="startEdit(ev)">
                  Bearbeiten
                </button>
                <button
                  class="btn btn-sm btn-outline-danger"
                  type="button"
                  :disabled="busy"
                  @click="deleteEvent(ev)"
                >
                  Löschen
                </button>
              </td>
            </tr>

            <!-- Auswertung (Bar vs. Strichliste, Peak-Hours, Getränke) -->
            <tr v-if="statsEventId === ev.id">
              <td colspan="5" class="p-2">
                <EventStatsPanel :key="ev.id" :event-id="ev.id" />
              </td>
            </tr>

            <!-- Drink groups panel -->
            <tr v-if="selectedEventId === ev.id">
              <td colspan="5" class="bg-body-tertiary">
                <div class="p-2">
                  <h3 class="h6 mb-3">Getränkegruppen — {{ selectedEvent?.name }}</h3>

                  <p v-if="groupsLoading" class="text-muted small mb-0">Lädt …</p>
                  <template v-else>
                    <div v-if="!groups.length" class="text-muted small mb-3">
                      Noch keine Getränkegruppen.
                    </div>
                    <div v-else class="row g-2 mb-3">
                      <div v-for="g in groups" :key="g.id" class="col-12 col-lg-6">
                        <div class="card">
                          <div class="card-body py-2">
                            <div class="d-flex justify-content-between align-items-center mb-2">
                              <span class="fw-semibold">{{ g.name }}</span>
                              <button
                                class="btn btn-sm btn-outline-danger"
                                type="button"
                                :disabled="busy"
                                @click="deleteGroup(g)"
                              >
                                Löschen
                              </button>
                            </div>
                            <div class="mb-2">
                              <span v-if="!g.products.length" class="text-muted small">Keine Produkte zugeordnet.</span>
                              <span
                                v-for="pid in g.products"
                                :key="pid"
                                class="badge bg-secondary me-1 mb-1"
                              >
                                {{ productName(pid) }}
                              </span>
                            </div>
                            <details>
                              <summary class="small text-primary" style="cursor: pointer">
                                Produkte zuordnen
                              </summary>
                              <div class="mt-2" style="max-height: 12rem; overflow-y: auto">
                                <div v-for="p in products" :key="p.id" class="form-check">
                                  <input
                                    :id="`g${g.id}-p${p.id}`"
                                    class="form-check-input"
                                    type="checkbox"
                                    :checked="g.products.includes(p.id)"
                                    :disabled="busy"
                                    @change="toggleGroupProduct(g, p.id)"
                                  />
                                  <label class="form-check-label small" :for="`g${g.id}-p${p.id}`">
                                    {{ p.name }}
                                  </label>
                                </div>
                              </div>
                            </details>
                          </div>
                        </div>
                      </div>
                    </div>

                    <!-- Add group -->
                    <div class="card">
                      <div class="card-body py-2">
                        <div class="fw-semibold small mb-2">Neue Getränkegruppe</div>
                        <div class="row g-2 align-items-end">
                          <div class="col-12 col-md-5">
                            <label class="form-label small mb-1">Name</label>
                            <input
                              v-model="newGroupName"
                              class="form-control form-control-sm"
                              placeholder="Cocktails"
                            />
                          </div>
                          <div class="col-12 col-md-7">
                            <label class="form-label small mb-1">Produkte</label>
                            <div class="border rounded p-2" style="max-height: 10rem; overflow-y: auto">
                              <span v-if="!products.length" class="text-muted small">Keine Produkte.</span>
                              <div v-for="p in products" :key="p.id" class="form-check">
                                <input
                                  :id="`new-p${p.id}`"
                                  class="form-check-input"
                                  type="checkbox"
                                  :checked="newGroupProducts.includes(p.id)"
                                  @change="toggleNewGroupProduct(p.id)"
                                />
                                <label class="form-check-label small" :for="`new-p${p.id}`">
                                  {{ p.name }}
                                </label>
                              </div>
                            </div>
                          </div>
                        </div>
                        <div class="d-flex justify-content-end mt-2">
                          <button
                            class="btn btn-primary btn-sm"
                            type="button"
                            :disabled="busy"
                            @click="addGroup"
                          >
                            + Gruppe anlegen
                          </button>
                        </div>
                      </div>
                    </div>
                  </template>
                </div>
              </td>
            </tr>
          </template>

          <tr v-if="!events.length">
            <td colspan="5" class="text-muted">Keine Veranstaltungen.</td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
</template>
