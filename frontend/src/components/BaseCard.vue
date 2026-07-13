<script setup lang="ts">
defineProps<{ title?: string }>();
</script>

<template>
  <div class="card h-100">
    <div v-if="title" class="card-header fw-semibold">{{ title }}</div>
    <div class="card-body">
      <slot />
    </div>
  </div>
</template>
