<script setup lang="ts">
import { ref } from "vue";

import AdminAnalyticsView from "@/modules/admin/AdminAnalyticsView.vue";
import AdminAuditView from "@/modules/admin/AdminAuditView.vue";
import AdminBarMonitorView from "@/modules/admin/AdminBarMonitorView.vue";
import AdminCatalogView from "@/modules/admin/AdminCatalogView.vue";
import AdminEventsView from "@/modules/admin/AdminEventsView.vue";
import AdminDashboardView from "@/modules/admin/AdminDashboardView.vue";
import AdminMemberBalancesView from "@/modules/admin/AdminMemberBalancesView.vue";
import AdminPaymentsView from "@/modules/admin/AdminPaymentsView.vue";
import AdminUsersView from "@/modules/admin/AdminUsersView.vue";
import InventoryView from "@/modules/admin/InventoryView.vue";
import InvoicesView from "@/modules/admin/InvoicesView.vue";

type Tab =
  | "dashboard"
  | "users"
  | "balances"
  | "payments"
  | "catalog"
  | "inventory"
  | "invoices"
  | "events"
  | "barmonitor"
  | "analytics"
  | "audit";

const tabs: { id: Tab; label: string }[] = [
  { id: "dashboard", label: "Übersicht" },
  { id: "users", label: "Nutzer" },
  { id: "balances", label: "Strichlisten" },
  { id: "payments", label: "Zahlungen" },
  { id: "catalog", label: "Getränke" },
  { id: "inventory", label: "Inventar" },
  { id: "invoices", label: "Rechnungen" },
  { id: "events", label: "Veranstaltungen" },
  { id: "barmonitor", label: "Bar-Monitor" },
  { id: "analytics", label: "Analysen" },
  { id: "audit", label: "Audit-Log" },
];

const tab = ref<Tab>("dashboard");
</script>

<template>
  <div>
    <h1 class="h3 mb-3">Admin-Panel</h1>

    <ul class="nav nav-tabs mb-3 sia-admin-tabs">
      <li v-for="t in tabs" :key="t.id" class="nav-item">
        <button class="nav-link" :class="{ active: tab === t.id }" type="button" @click="tab = t.id">
          {{ t.label }}
        </button>
      </li>
    </ul>

    <AdminDashboardView v-if="tab === 'dashboard'" />
    <AdminUsersView v-else-if="tab === 'users'" />
    <AdminMemberBalancesView v-else-if="tab === 'balances'" />
    <AdminPaymentsView v-else-if="tab === 'payments'" />
    <AdminCatalogView v-else-if="tab === 'catalog'" />
    <InventoryView v-else-if="tab === 'inventory'" />
    <InvoicesView v-else-if="tab === 'invoices'" />
    <AdminEventsView v-else-if="tab === 'events'" />
    <AdminBarMonitorView v-else-if="tab === 'barmonitor'" />
    <AdminAnalyticsView v-else-if="tab === 'analytics'" />
    <AdminAuditView v-else-if="tab === 'audit'" />
  </div>
</template>
