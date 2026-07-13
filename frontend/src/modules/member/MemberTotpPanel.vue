<script setup lang="ts">
import { onMounted, ref } from "vue";

import api from "@/api/client";
import { authApi, type TrustedDevice } from "@/api/auth";
import BaseCard from "@/components/BaseCard.vue";

interface EnrollResponse {
  config_url: string;
  secret: string;
  qr: string;
}
interface StatusResponse {
  enrolled: boolean;
}

const loading = ref(true);
const enrolled = ref(false);

const enrolling = ref(false);
const verifying = ref(false);

const configUrl = ref("");
const secret = ref("");
const qr = ref("");
const token = ref("");

const message = ref("");
const messageType = ref<"success" | "danger">("success");
const copied = ref(false);

function setMessage(type: "success" | "danger", text: string) {
  messageType.value = type;
  message.value = text;
}

async function loadStatus() {
  loading.value = true;
  try {
    const { data } = await api.get<StatusResponse>("/auth/totp/status/");
    enrolled.value = data.enrolled;
  } finally {
    loading.value = false;
  }
}

// --- Trusted devices ("dieses Gerät merken") ---
const devices = ref<TrustedDevice[]>([]);
const revoking = ref<number | null>(null);

async function loadDevices() {
  try {
    const { data } = await authApi.devices();
    devices.value = data;
  } catch {
    devices.value = [];
  }
}

async function revokeDevice(d: TrustedDevice) {
  revoking.value = d.id;
  try {
    await authApi.revokeDevice(d.id);
    await loadDevices();
  } catch {
    setMessage("danger", "Gerät konnte nicht entfernt werden.");
  } finally {
    revoking.value = null;
  }
}

function deviceLabel(d: TrustedDevice): string {
  const ua = d.label;
  if (/android/i.test(ua)) return "Android-Gerät";
  if (/iphone|ipad|ios/i.test(ua)) return "iPhone/iPad";
  if (/windows/i.test(ua)) return "Windows-PC";
  if (/mac os|macintosh/i.test(ua)) return "Mac";
  if (/linux/i.test(ua)) return "Linux-Gerät";
  return "Gerät";
}
function fmtDate(s: string | null) {
  return s
    ? new Date(s).toLocaleDateString("de-DE", { dateStyle: "medium" })
    : "—";
}

onMounted(() => {
  loadStatus();
  loadDevices();
});

async function startEnroll() {
  enrolling.value = true;
  message.value = "";
  try {
    const { data } = await api.post<EnrollResponse>("/auth/totp/enroll/");
    configUrl.value = data.config_url;
    secret.value = data.secret;
    qr.value = data.qr;
    token.value = "";
  } catch {
    setMessage("danger", "2FA-Einrichtung konnte nicht gestartet werden.");
  } finally {
    enrolling.value = false;
  }
}

async function verify() {
  const code = token.value.trim();
  if (code.length < 6) {
    setMessage("danger", "Bitte den 6-stelligen Code eingeben.");
    return;
  }
  verifying.value = true;
  message.value = "";
  try {
    await api.post("/auth/totp/verify/", { token: code });
    setMessage("success", "2FA erfolgreich aktiviert.");
    configUrl.value = "";
    secret.value = "";
    qr.value = "";
    token.value = "";
    await loadStatus();
  } catch {
    setMessage("danger", "Code ungültig. Bitte erneut versuchen.");
  } finally {
    verifying.value = false;
  }
}

async function copySecret() {
  try {
    await navigator.clipboard.writeText(secret.value);
    copied.value = true;
    window.setTimeout(() => (copied.value = false), 1500);
  } catch {
    copied.value = false;
  }
}
</script>

<template>
  <BaseCard title="Zwei-Faktor-Authentifizierung (2FA)">
    <p v-if="loading" class="text-muted small mb-0">Lädt …</p>

    <template v-else>
      <div v-if="message" class="alert py-2" :class="`alert-${messageType}`">{{ message }}</div>

      <!-- Already enrolled -->
      <div v-if="enrolled && !configUrl">
        <p class="mb-0">
          <span class="badge bg-success me-2">Aktiv</span>
          Dein Konto ist mit einer Authenticator-App geschützt.
        </p>

        <div v-if="devices.length" class="mt-3">
          <h3 class="h6 small text-muted mb-2">Vertraute Geräte (ohne Code-Abfrage)</h3>
          <ul class="list-group list-group-flush">
            <li
              v-for="d in devices"
              :key="d.id"
              class="list-group-item d-flex justify-content-between align-items-center px-0 py-2"
            >
              <span class="small">
                {{ deviceLabel(d) }}
                <span v-if="d.current" class="badge bg-secondary ms-1">dieses Gerät</span>
                <span v-if="d.expired" class="badge bg-warning text-dark ms-1">abgelaufen</span>
                <span class="text-muted d-block" style="font-size: 0.72rem">
                  zuletzt {{ fmtDate(d.last_seen_at) }} · gültig bis {{ fmtDate(d.expires_at) }}
                </span>
              </span>
              <button
                class="btn btn-outline-danger btn-sm"
                type="button"
                :disabled="revoking === d.id"
                @click="revokeDevice(d)"
              >
                Entfernen
              </button>
            </li>
          </ul>
        </div>
      </div>

      <!-- Not yet enrolled, before starting -->
      <div v-else-if="!configUrl">
        <p class="text-muted small">
          Schütze deinen Zugang zusätzlich mit einer Authenticator-App
          (z. B. Google Authenticator, Aegis, FreeOTP).
        </p>
        <button class="btn btn-primary btn-sm" type="button" :disabled="enrolling" @click="startEnroll">
          {{ enrolling ? "Wird vorbereitet …" : "2FA einrichten" }}
        </button>
      </div>

      <!-- Enrollment in progress: show secret + URI + verify -->
      <div v-else>
        <ol class="small ps-3 mb-3">
          <li>Öffne deine Authenticator-App und füge ein neues Konto hinzu.</li>
          <li>Scanne den QR-Code oder gib den Schlüssel manuell ein.</li>
          <li>Gib den angezeigten 6-stelligen Code unten ein.</li>
        </ol>

        <div class="row g-3 align-items-start mb-3">
          <div class="col-auto">
            <img
              :src="qr"
              width="180"
              height="180"
              alt="QR-Code für 2FA"
              class="border rounded"
            />
          </div>
          <div class="col">
            <label class="form-label small mb-1">Schlüssel (manuelle Eingabe)</label>
            <div class="input-group input-group-sm mb-2">
              <input class="form-control font-monospace" :value="secret" readonly />
              <button class="btn btn-outline-secondary" type="button" @click="copySecret">
                {{ copied ? "Kopiert" : "Kopieren" }}
              </button>
            </div>
            <label class="form-label small mb-1">otpauth-URI</label>
            <textarea
              class="form-control form-control-sm font-monospace"
              rows="3"
              :value="configUrl"
              readonly
            ></textarea>
          </div>
        </div>

        <form class="row g-2 align-items-end" @submit.prevent="verify">
          <div class="col-auto">
            <label class="form-label small mb-1">6-stelliger Code</label>
            <input
              v-model="token"
              inputmode="numeric"
              maxlength="6"
              autocomplete="one-time-code"
              class="form-control form-control-sm"
              placeholder="123456"
              style="width: 8rem"
            />
          </div>
          <div class="col-auto">
            <button class="btn btn-primary btn-sm" type="submit" :disabled="verifying">
              {{ verifying ? "Prüft …" : "Bestätigen & aktivieren" }}
            </button>
          </div>
        </form>
      </div>
    </template>
  </BaseCard>
</template>
