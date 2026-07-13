<script setup lang="ts">
import { onMounted, ref } from "vue";

import api from "@/api/client";

interface KioskToken {
  id: number;
  label: string;
  token: string;
  is_active: boolean;
  last_used_at: string | null;
  created_at: string;
}

const tokens = ref<KioskToken[]>([]);
const label = ref("");
const busy = ref(false);
const message = ref("");
const messageType = ref<"success" | "danger">("success");
const copiedId = ref<number | null>(null);

function setMessage(type: "success" | "danger", text: string) {
  messageType.value = type;
  message.value = text;
}

async function load() {
  const { data } = await api.get<KioskToken[]>("/catalog/admin/kiosk-tokens/");
  tokens.value = data;
}
onMounted(load);

async function create() {
  busy.value = true;
  message.value = "";
  try {
    await api.post("/catalog/admin/kiosk-tokens/", { label: label.value.trim() });
    label.value = "";
    await load();
    setMessage("success", "Kiosk-Link erstellt.");
  } catch {
    setMessage("danger", "Erstellen fehlgeschlagen.");
  } finally {
    busy.value = false;
  }
}

async function revoke(t: KioskToken) {
  busy.value = true;
  message.value = "";
  try {
    await api.delete(`/catalog/admin/kiosk-tokens/${t.id}/`);
    await load();
    setMessage("success", `Link „${t.label || t.id}" widerrufen.`);
  } catch {
    setMessage("danger", "Widerrufen fehlgeschlagen.");
  } finally {
    busy.value = false;
  }
}

function urlFor(t: KioskToken): string {
  return `${window.location.origin}/karte?key=${t.token}`;
}

async function copyUrl(t: KioskToken) {
  try {
    await navigator.clipboard.writeText(urlFor(t));
    copiedId.value = t.id;
    window.setTimeout(() => (copiedId.value = null), 1500);
  } catch {
    copiedId.value = null;
  }
}

function fmtDate(s: string | null) {
  return s
    ? new Date(s).toLocaleString("de-DE", { dateStyle: "short", timeStyle: "short" })
    : "nie";
}
</script>

<template>
  <div class="card mt-4">
    <div class="card-header fw-semibold">Getränkekarte (Kiosk-Bildschirme)</div>
    <div class="card-body">
      <p class="text-muted small">
        Jeder Bildschirm bekommt einen eigenen Link auf <code>/karte</code>. Die Karte zeigt bei
        aktiver Veranstaltung deren Getränkegruppen, sonst den kompletten Katalog — ausverkaufte
        Artikel werden automatisch markiert. Links lassen sich hier jederzeit widerrufen.
      </p>

      <div v-if="message" class="alert py-2" :class="`alert-${messageType}`">{{ message }}</div>

      <form class="d-flex gap-2 mb-3" @submit.prevent="create">
        <input
          v-model="label"
          class="form-control form-control-sm"
          placeholder="Bezeichnung, z. B. „TV über der Bar“"
          style="max-width: 20rem"
        />
        <button class="btn btn-primary btn-sm" type="submit" :disabled="busy">
          + Link erstellen
        </button>
      </form>

      <div class="table-responsive">
        <table class="table table-sm align-middle mb-0">
          <thead>
            <tr>
              <th>Bezeichnung</th>
              <th>Link</th>
              <th>Zuletzt genutzt</th>
              <th></th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="t in tokens" :key="t.id">
              <td class="small">{{ t.label || "—" }}</td>
              <td>
                <div class="d-flex align-items-center gap-2">
                  <code class="small text-truncate" style="max-width: 16rem">{{ urlFor(t) }}</code>
                  <button
                    class="btn btn-outline-secondary btn-sm"
                    type="button"
                    @click="copyUrl(t)"
                  >
                    {{ copiedId === t.id ? "Kopiert" : "Kopieren" }}
                  </button>
                </div>
              </td>
              <td class="small text-muted">{{ fmtDate(t.last_used_at) }}</td>
              <td class="text-end">
                <button
                  class="btn btn-outline-danger btn-sm"
                  type="button"
                  :disabled="busy"
                  @click="revoke(t)"
                >
                  Widerrufen
                </button>
              </td>
            </tr>
            <tr v-if="!tokens.length">
              <td colspan="4" class="text-muted small">Noch keine Kiosk-Links.</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </div>
</template>
