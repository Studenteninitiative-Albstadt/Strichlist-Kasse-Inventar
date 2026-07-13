<script setup lang="ts">
import { storeToRefs } from "pinia";

import AppLogo from "@/components/AppLogo.vue";
import { useAuthStore } from "@/stores/auth";

// The router guard awaits the session hydrate before the first navigation —
// show a branded splash instead of a blank page during that moment.
const { ready } = storeToRefs(useAuthStore());
</script>

<template>
  <Transition name="sia-splash">
    <div v-if="!ready" class="sia-splash">
      <AppLogo variant="login" tone="light" />
      <div class="sia-splash__bar"><span></span></div>
    </div>
  </Transition>
  <router-view />
</template>
