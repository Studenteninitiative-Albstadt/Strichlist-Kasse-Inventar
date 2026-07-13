<script setup lang="ts">
import { ref } from "vue";
import { useRouter } from "vue-router";

import AppLogo from "@/components/AppLogo.vue";
import { useSession } from "@/composables/useSession";
import { homeRouteNameForUser } from "@/stores/auth";

const router = useRouter();
const { login, user } = useSession();

const username = ref("");
const secret = ref("");
const otp = ref("");
const rememberDevice = ref(true);
const totpStep = ref(false);
const error = ref("");
const busy = ref(false);

// Dev-only convenience — must never render in a production build.
const isDev = import.meta.env.DEV;

async function onSubmit() {
  error.value = "";
  busy.value = true;
  try {
    const result = await login(username.value.trim(), secret.value, {
      otp: totpStep.value ? otp.value.trim() : undefined,
      rememberDevice: rememberDevice.value,
    });
    if (result === "totp_required") {
      totpStep.value = true;
      return;
    }
    // Route directly to the user's area (deterministic; no reliance on the
    // home -> login -> role redirect chain).
    router.push({ name: homeRouteNameForUser(user.value) });
  } catch {
    error.value = totpStep.value
      ? "Ungültiger TOTP-Code."
      : "Ungültige Zugangsdaten.";
  } finally {
    busy.value = false;
  }
}

function backToCredentials() {
  totpStep.value = false;
  otp.value = "";
  error.value = "";
}
</script>

<template>
  <div class="auth-card">
    <div class="text-center mb-4">
      <AppLogo variant="login" />
    </div>

    <div class="card auth-card-inner shadow">
      <div class="card-body">
        <h1 class="h5 mb-1 text-center">Anmelden</h1>
        <p class="text-muted small text-center mb-4">Strichliste · Kasse · Inventar</p>

        <div v-if="error" class="alert alert-danger py-2 small">{{ error }}</div>

        <form @submit.prevent="onSubmit">
          <template v-if="!totpStep">
            <div class="mb-3">
              <label class="form-label" for="username">Benutzer</label>
              <input
                id="username"
                v-model="username"
                type="text"
                class="form-control"
                autocomplete="username"
                placeholder="Benutzername"
                :disabled="busy"
              />
            </div>

            <div class="mb-3">
              <label class="form-label" for="secret">PIN / Passwort</label>
              <input
                id="secret"
                v-model="secret"
                type="password"
                class="form-control"
                autocomplete="current-password"
                placeholder="••••"
                :disabled="busy"
              />
            </div>
          </template>

          <template v-else>
            <div class="mb-3">
              <label class="form-label" for="otp">Code aus deiner Authenticator-App</label>
              <input
                id="otp"
                v-model="otp"
                type="text"
                inputmode="numeric"
                autocomplete="one-time-code"
                maxlength="6"
                class="form-control text-center fs-4"
                placeholder="123456"
                :disabled="busy"
                autofocus
              />
            </div>
            <div class="form-check mb-3">
              <input
                id="remember"
                v-model="rememberDevice"
                class="form-check-input"
                type="checkbox"
                :disabled="busy"
              />
              <label class="form-check-label small" for="remember">
                Dieses Gerät 6 Monate merken
              </label>
            </div>
          </template>

          <button type="submit" class="btn btn-primary w-100" :disabled="busy">
            {{ busy ? "Anmelden …" : totpStep ? "Code bestätigen" : "Anmelden" }}
          </button>
          <button
            v-if="totpStep"
            type="button"
            class="btn btn-link btn-sm w-100 mt-1 text-decoration-none"
            :disabled="busy"
            @click="backToCredentials"
          >
            ← Zurück
          </button>
        </form>
      </div>
    </div>

    <details v-if="isDev" class="text-secondary small mt-3">
      <summary class="text-center" style="cursor: pointer">Test-Zugänge (Dev)</summary>
      <ul class="mt-2 mb-0 ps-3">
        <li><code>admin</code> / admin-dev-2026 — Admin (alles)</li>
        <li><code>bar1</code> / pass1234 — Bar-Betrieb</li>
        <li><code>member1</code> / pass1234 (oder PIN <code>2222</code>) — Mitglied</li>
        <li><code>ausschuss1</code> / pass1234 (PIN <code>1111</code>) — Mitglied + Ausschuss</li>
      </ul>
    </details>

    <p class="text-center mt-3 mb-0">
      <router-link class="text-secondary small me-3" :to="{ name: 'impressum' }">Impressum</router-link>
      <router-link class="text-secondary small" :to="{ name: 'datenschutz' }">Datenschutz</router-link>
    </p>
  </div>
</template>

<style scoped>
/* The login sits on the black brand surface in BOTH themes; the card itself
   follows the active color scheme (white in light, elevated dark in dark). */
.auth-card-inner {
  color: var(--bs-body-color);
}
</style>
