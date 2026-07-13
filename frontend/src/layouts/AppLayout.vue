<script setup lang="ts">
import AppNavbar from "@/components/AppNavbar.vue";
</script>

<template>
  <div class="min-vh-100 d-flex flex-column">
    <AppNavbar />
    <main class="container py-4 flex-grow-1">
      <router-view />
    </main>
  </div>
</template>
