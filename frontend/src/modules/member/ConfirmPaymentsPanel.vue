<script setup lang="ts">
import { onMounted, ref } from "vue";

import api from "@/api/client";
import BaseCard from "@/components/BaseCard.vue";

interface PaymentRequest {
  id: string;
  member: string;
  amount: string;
  state: string;
  requested_by: string;
  confirmer: string | null;
  created_at: string;
}

const requests = ref<PaymentRequest[]>([]);
const loading = ref(true);
const rowBusy = ref<string | null>(null);

// Signature step: confirming requires re-entering the OWN PIN, even in a
// logged-in session — nobody can approve money from an unattended device.
const pinFor = ref<string | null>(null); // request id with the PIN field open
const pin = ref("");

const message = ref("");
const messageType = ref<"success" | "danger">("success");

function setMessage(type: "success" | "danger", text: string) {
  messageType.value = type;
  message.value = text;
}

async function load() {
  loading.value = true;
  try {
    const { data } = await api.get<PaymentRequest[]>("/members/payment-requests/");
    requests.value = data;
  } finally {
    loading.value = false;
  }
}
onMounted(load);

defineExpose({ refresh: load });

function openPin(pr: PaymentRequest) {
  pinFor.value = pinFor.value === pr.id ? null : pr.id;
  pin.value = "";
}

async function confirm(pr: PaymentRequest) {
  rowBusy.value = pr.id;
  message.value = "";
  try {
    await api.post(`/members/payment-requests/${pr.id}/confirm/`, {
      pin: pin.value,
    });
    setMessage(
      "success",
      `Zahlung von ${pr.member} über ${eur(pr.amount)} bestätigt.`,
    );
    pinFor.value = null;
    await load();
  } catch (err: unknown) {
    const resp =
      typeof err === "object" && err !== null && "response" in err
        ? (err as { response?: { status?: number; data?: { detail?: string } } }).response
        : undefined;
    if (resp?.status === 403) {
      setMessage(
        "danger",
        resp.data?.detail ??
          "Bestätigung abgelehnt — eigene Anfragen oder fehlende Berechtigung.",
      );
      await load();
    } else {
      setMessage("danger", resp?.data?.detail ?? "Bestätigung fehlgeschlagen.");
    }
  } finally {
    pin.value = "";
    rowBusy.value = null;
  }
}

function eur(v: string | number) {
  return Number(v).toFixed(2).replace(".", ",") + " €";
}
function fmtDate(s: string) {
  return new Date(s).toLocaleString("de-DE", { dateStyle: "short", timeStyle: "short" });
}
</script>

<template>
  <BaseCard title="Zahlungen bestätigen (4-Augen)">
    <div v-if="message" class="alert py-2" :class="`alert-${messageType}`">{{ message }}</div>

    <p v-if="loading" class="text-muted small mb-0">Lädt …</p>
    <p v-else-if="!requests.length" class="text-muted small mb-0">
      Keine offenen Zahlungsanfragen für dich.
    </p>
    <ul v-else class="list-unstyled mb-0">
      <li v-for="pr in requests" :key="pr.id" class="border-bottom py-2">
        <div class="d-flex justify-content-between align-items-center gap-2">
          <span>
            <span class="fw-semibold">{{ pr.member }}</span>
            <span v-if="pr.confirmer" class="badge badge-sia ms-1">an dich gerichtet</span>
            <span class="d-block text-muted small">
              beantragt von {{ pr.requested_by }} · {{ fmtDate(pr.created_at) }}
            </span>
          </span>
          <span class="d-flex align-items-center gap-2 text-nowrap">
            <strong>{{ eur(pr.amount) }}</strong>
            <button
              class="btn btn-sm"
              :class="pinFor === pr.id ? 'btn-outline-secondary' : 'btn-primary'"
              type="button"
              @click="openPin(pr)"
            >
              {{ pinFor === pr.id ? "Abbrechen" : "Bestätigen" }}
            </button>
          </span>
        </div>

        <!-- PIN signature step -->
        <form
          v-if="pinFor === pr.id"
          class="d-flex gap-2 mt-2"
          @submit.prevent="confirm(pr)"
        >
          <input
            v-model="pin"
            type="password"
            inputmode="numeric"
            class="form-control form-control-sm"
            style="max-width: 9rem"
            placeholder="Deine PIN"
            autocomplete="off"
            autofocus
          />
          <button
            class="btn btn-primary btn-sm"
            type="submit"
            :disabled="rowBusy === pr.id || !pin"
          >
            {{ rowBusy === pr.id ? "Prüft …" : `Mit PIN bestätigen` }}
          </button>
        </form>
      </li>
    </ul>
  </BaseCard>
</template>
