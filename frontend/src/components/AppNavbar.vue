<script setup lang="ts">
import { useRouter } from "vue-router";

import AppLogo from "@/components/AppLogo.vue";
import { useSession } from "@/composables/useSession";
import { useTheme } from "@/composables/useTheme";

const { user, hasRole, logout } = useSession();
const { theme, toggleTheme } = useTheme();
const router = useRouter();

/**
 * Nav items require ACTUAL group membership (no superuser bypass): an admin is
 * no real person at the bar and has no own tally — they only need the admin
 * panel. `hasRole` (with bypass) stays in use for the Admin link so a
 * superuser without groups can still administrate.
 */
function inGroup(name: string): boolean {
  return user.value?.roles.includes(name) ?? false;
}

async function onLogout() {
  await logout();
  router.push({ name: "login" });
}
</script>

<template>
  <nav class="navbar navbar-expand navbar-dark sia-navbar">
    <div class="container">
      <router-link class="navbar-brand d-flex align-items-center" :to="{ name: 'home' }">
        <AppLogo variant="navbar" />
      </router-link>

      <ul class="navbar-nav me-auto">
        <li v-if="inGroup('Bar')" class="nav-item">
          <router-link class="nav-link" :to="{ name: 'bar' }">Bar-Betrieb</router-link>
        </li>
        <li v-if="inGroup('Mitglied')" class="nav-item">
          <router-link class="nav-link" :to="{ name: 'member' }">Strichliste</router-link>
        </li>
        <li v-if="hasRole('Admin')" class="nav-item">
          <router-link class="nav-link" :to="{ name: 'admin' }">Admin-Panel</router-link>
        </li>
      </ul>

      <span v-if="user" class="navbar-text me-3 small">
        {{ user.displayName }}
        <span v-if="user.roles.length" class="text-secondary">· {{ user.roles.join(", ") }}</span>
      </span>
      <button
        class="btn btn-outline-light btn-sm me-2"
        type="button"
        :title="theme === 'dark' ? 'Helles Design' : 'Dunkles Design'"
        :aria-label="theme === 'dark' ? 'Helles Design aktivieren' : 'Dunkles Design aktivieren'"
        @click="toggleTheme"
      >
        {{ theme === "dark" ? "☀" : "☾" }}
      </button>
      <button class="btn btn-outline-light btn-sm" type="button" @click="onLogout">
        Abmelden
      </button>
    </div>
  </nav>
</template>
