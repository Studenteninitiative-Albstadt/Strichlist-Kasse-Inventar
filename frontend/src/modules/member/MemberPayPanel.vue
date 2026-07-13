<script setup lang="ts">
import { onMounted, ref } from "vue";

import api from "@/api/client";
import BaseCard from "@/components/BaseCard.vue";

interface TallyResponse {
  total: string;
  count: number;
}

interface PaymentRequest {
  id: string;
  amount: string;
  state: string;
  confirmer: string | null;
  created_at: string;
}

// Passed down from MemberHomeView: seconds the last stroke can still be
// undone. While it runs, requesting payment is blocked (the amount could
// still change) — the panel shows a countdown instead.
const props = withDefaults(defineProps<{ undoSecondsLeft?: number }>(), {
  undoSecondsLeft: 0,
});

const total = ref(0);
const count = ref(0);
const loading = ref(true);
const requesting = ref(false);
const pending = ref<PaymentRequest | null>(null);

const message = ref("");
const messageType = ref<"success" | "danger">("success");

const stateLabel: Record<string, string> = {
  pending: "Wartet auf Bestätigung",
  confirmed: "Bestätigt",
  rejected: "Abgelehnt",
  cancelled: "Storniert",
};

function setMessage(type: "success" | "danger", text: string) {
  messageType.value = type;
  message.value = text;
}

async function loadTotal() {
  loading.value = true;
  try {
    const { data } = await api.get<TallyResponse>("/members/me/tally/");
    total.value = Number(data.total);
    count.value = data.count;
  } finally {
    loading.value = false;
  }
}

async function loadPending() {
  try {
    const { data } = await api.get<{ pending: PaymentRequest | null }>("/members/me/pay/");
    pending.value = data.pending;
  } catch {
    /* non-critical — panel still works without the pending state */
  }
}

onMounted(() => {
  loadTotal();
  loadPending();
});

// MemberHomeView calls this after every stroke/undo so the open amount is
// always current without a page reload.
async function refresh() {
  await Promise.all([loadTotal(), loadPending()]);
}
defineExpose({ refresh });

// Optional: direct the request at ONE named confirmer (approves on their own
// device with their own PIN — no PIN sharing).
const confirmerName = ref("");

async function requestPayment() {
  requesting.value = true;
  message.value = "";
  try {
    const { data } = await api.post<PaymentRequest>("/members/me/pay/", {
      confirmer_username: confirmerName.value.trim() || undefined,
    });
    pending.value = data;
    setMessage(
      "success",
      "Zahlungsanfrage erstellt. Ein zweites Mitglied muss diese nun bestätigen (4-Augen-Prinzip).",
    );
    await loadTotal();
  } catch (err: unknown) {
    const detail =
      typeof err === "object" && err !== null && "response" in err
        ? (err as { response?: { data?: { detail?: string } } }).response?.data?.detail
        : undefined;
    setMessage("danger", detail ?? "Zahlungsanfrage fehlgeschlagen.");
    await loadPending();
  } finally {
    requesting.value = false;
  }
}

// --- Inline four-eyes confirmation: a second (authorised) member enters
// --- their name + PIN directly on this device.
const confirmName = ref("");
const confirmPin = ref("");
const confirming = ref(false);

async function confirmWithPin() {
  if (!pending.value) return;
  confirming.value = true;
  message.value = "";
  try {
    await api.post(`/members/payment-requests/${pending.value.id}/confirm-with-pin/`, {
      username: confirmName.value.trim(),
      pin: confirmPin.value,
    });
    pending.value = null;
    confirmName.value = "";
    confirmPin.value = "";
    setMessage("success", "Zahlung bestätigt — Strichliste ausgeglichen.");
    await loadTotal();
  } catch (err: unknown) {
    const detail =
      typeof err === "object" && err !== null && "response" in err
        ? (err as { response?: { data?: { detail?: string } } }).response?.data?.detail
        : undefined;
    setMessage("danger", detail ?? "Bestätigung fehlgeschlagen.");
  } finally {
    confirmPin.value = "";
    confirming.value = false;
  }
}

const cancelling = ref(false);

async function cancelPending() {
  if (!pending.value) return;
  cancelling.value = true;
  message.value = "";
  try {
    await api.post(`/members/payment-requests/${pending.value.id}/cancel/`);
    pending.value = null;
    setMessage("success", "Zahlungsanfrage storniert.");
    await loadTotal();
  } catch {
    setMessage("danger", "Stornieren fehlgeschlagen.");
    await loadPending();
  } finally {
    cancelling.value = false;
  }
}

function eur(n: number | string) {
  return Number(n).toFixed(2).replace(".", ",") + " €";
}
function fmtDate(s: string) {
  return new Date(s).toLocaleString("de-DE", { dateStyle: "short", timeStyle: "short" });
}
</script>

<template>
  <BaseCard title="Bezahlen (4-Augen-Prinzip)">
    <p v-if="loading" class="text-muted small mb-0">Lädt …</p>
    <div v-else>
      <div class="d-flex justify-content-between align-items-baseline mb-1">
        <span class="text-muted small">Offener Betrag</span>
        <span class="h4 mb-0">{{ eur(total) }}</span>
      </div>
      <p class="text-muted small">{{ count }} Striche offen</p>

      <div v-if="message" class="alert py-2" :class="`alert-${messageType}`">{{ message }}</div>

      <div v-if="!pending" class="mb-2">
        <label class="form-label small mb-1" for="confirmer-name">
          Bestätiger (optional — bestätigt auf dem eigenen Gerät)
        </label>
        <input
          id="confirmer-name"
          v-model="confirmerName"
          class="form-control form-control-sm"
          placeholder="Benutzername, leer = alle Berechtigten"
          autocomplete="off"
          :disabled="requesting"
        />
      </div>

      <button
        class="btn btn-primary w-100"
        type="button"
        :disabled="requesting || total <= 0 || pending !== null || props.undoSecondsLeft > 0"
        @click="requestPayment"
      >
        {{
          props.undoSecondsLeft > 0
            ? `Storno-Fenster läuft … (${props.undoSecondsLeft} s)`
            : requesting
              ? "Erstelle Anfrage …"
              : "Jetzt bezahlen (4-Augen)"
        }}
      </button>

      <p v-if="total <= 0 && !pending" class="text-muted small mt-2 mb-0">
        Kein offener Betrag zu bezahlen.
      </p>

      <!-- Pending request status -->
      <div v-if="pending" class="border rounded p-2 mt-3 bg-body-tertiary">
        <div class="d-flex justify-content-between align-items-center">
          <span class="fw-semibold small">Deine Zahlungsanfrage</span>
          <span class="badge bg-warning text-dark">
            {{ stateLabel[pending.state] ?? pending.state }}
          </span>
        </div>
        <div class="d-flex justify-content-between small mt-1">
          <span class="text-muted">{{ fmtDate(pending.created_at) }}</span>
          <strong>{{ eur(pending.amount) }}</strong>
        </div>
        <p v-if="pending.confirmer" class="small mb-0 mt-1">
          Gerichtet an: <strong>{{ pending.confirmer }}</strong> — bestätigt auf dem
          eigenen Gerät unter „Zahlungen bestätigen".
        </p>
        <!-- Inline four-eyes confirmation on THIS device -->
        <form v-if="pending.state === 'pending'" class="border-top pt-2 mt-2" @submit.prevent="confirmWithPin">
          <p class="small fw-semibold mb-2">
            Bestätigung durch zweite Person (Ausschuss) — direkt hier:
          </p>
          <div class="row g-2">
            <div class="col-7">
              <input
                v-model="confirmName"
                class="form-control form-control-sm"
                placeholder="Benutzername"
                autocomplete="off"
                :disabled="confirming"
              />
            </div>
            <div class="col-5">
              <input
                v-model="confirmPin"
                type="password"
                inputmode="numeric"
                class="form-control form-control-sm"
                placeholder="PIN"
                autocomplete="off"
                :disabled="confirming"
              />
            </div>
            <div class="col-12">
              <button
                class="btn btn-primary btn-sm w-100"
                type="submit"
                :disabled="confirming || !confirmName || !confirmPin"
              >
                {{ confirming ? "Prüft …" : "Zahlung bestätigen (4-Augen)" }}
              </button>
            </div>
          </div>
          <p class="text-muted mb-0 mt-2" style="font-size: 0.72rem">
            Alternativ kann die Person die Anfrage auch in ihrem eigenen Konto unter
            „Zahlungen bestätigen" freigeben.
          </p>
        </form>
        <button
          v-if="pending.state === 'pending'"
          class="btn btn-outline-danger btn-sm w-100 mt-2"
          type="button"
          :disabled="cancelling"
          @click="cancelPending"
        >
          {{ cancelling ? "Storniere …" : "Anfrage stornieren" }}
        </button>
      </div>
    </div>
  </BaseCard>
</template>
