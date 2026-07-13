<script setup lang="ts">
import { computed, onMounted, reactive, ref } from "vue";

import api from "@/api/client";

type Kind = "bar_staff" | "member" | "admin";

interface AdminUser {
  id: number;
  username: string;
  display_name: string;
  kind: string;
  is_active: boolean;
  role_names: string[];
  is_locked: boolean;
}

interface CreatePayload {
  username: string;
  display_name: string;
  kind: Kind;
  password?: string;
  pin?: string;
  roles: string[];
}

const ALL_ROLES = ["Bar", "Mitglied", "Ausschuss", "Admin"];

const users = ref<AdminUser[]>([]);
const roles = ref<string[]>([]);
const loading = ref(true);
const saving = ref(false);
const rowBusy = ref<number | null>(null);

const message = ref("");
const messageType = ref<"success" | "danger">("success");

const kindLabel: Record<string, string> = {
  member: "Mitglied",
  bar_staff: "Bar-Personal",
  admin: "Admin",
};

const form = reactive<{
  username: string;
  display_name: string;
  kind: Kind;
  password: string;
  pin: string;
  roles: Record<string, boolean>;
}>({
  username: "",
  display_name: "",
  kind: "member",
  password: "",
  pin: "",
  roles: {},
});

/** Roles to offer in the UI: backend list if present, else the known set. */
const roleOptions = computed(() => (roles.value.length ? roles.value : ALL_ROLES));

function setMessage(type: "success" | "danger", text: string) {
  messageType.value = type;
  message.value = text;
}

async function loadUsers() {
  const { data } = await api.get<AdminUser[]>("/users/");
  users.value = data;
}
async function loadRoles() {
  try {
    const { data } = await api.get<string[]>("/roles/");
    roles.value = data;
  } catch {
    roles.value = [];
  }
}

onMounted(async () => {
  loading.value = true;
  try {
    await Promise.all([loadUsers(), loadRoles()]);
  } finally {
    loading.value = false;
  }
});

function selectedRoles(): string[] {
  return roleOptions.value.filter((r) => form.roles[r]);
}

function resetForm() {
  form.username = "";
  form.display_name = "";
  form.kind = "member";
  form.password = "";
  form.pin = "";
  form.roles = {};
}

async function createUser() {
  if (!form.username.trim()) {
    setMessage("danger", "Benutzername ist erforderlich.");
    return;
  }
  if (!form.password && !form.pin) {
    setMessage("danger", "Passwort oder PIN angeben.");
    return;
  }
  saving.value = true;
  message.value = "";
  try {
    const payload: CreatePayload = {
      username: form.username.trim(),
      display_name: form.display_name.trim(),
      kind: form.kind,
      roles: selectedRoles(),
    };
    if (form.password) payload.password = form.password;
    if (form.pin) payload.pin = form.pin;
    await api.post("/users/", payload);
    await loadUsers();
    resetForm();
    setMessage("success", "Nutzer angelegt.");
  } catch {
    setMessage("danger", "Anlegen fehlgeschlagen (Benutzername evtl. vergeben?).");
  } finally {
    saving.value = false;
  }
}

async function patchUser(u: AdminUser, patch: Record<string, unknown>, okMsg: string) {
  rowBusy.value = u.id;
  message.value = "";
  try {
    await api.patch(`/users/${u.id}/`, patch);
    await loadUsers();
    setMessage("success", okMsg);
  } catch {
    setMessage("danger", "Aktion fehlgeschlagen.");
  } finally {
    rowBusy.value = null;
  }
}

function toggleActive(u: AdminUser) {
  patchUser(
    u,
    { is_active: !u.is_active },
    u.is_active ? `"${u.username}" deaktiviert.` : `"${u.username}" aktiviert.`,
  );
}

// --- Modal-based row actions (roles / password / PIN) ---
type DialogMode = "roles" | "password" | "pin";

const dialog = reactive<{
  open: boolean;
  mode: DialogMode;
  user: AdminUser | null;
  value: string;
  roleChecks: Record<string, boolean>;
}>({ open: false, mode: "roles", user: null, value: "", roleChecks: {} });

const dialogTitle = computed(() => {
  if (!dialog.user) return "";
  const titles: Record<DialogMode, string> = {
    roles: `Rollen für „${dialog.user.username}"`,
    password: `Neues Passwort für „${dialog.user.username}"`,
    pin: `Neue PIN für „${dialog.user.username}"`,
  };
  return titles[dialog.mode];
});

function openDialog(mode: DialogMode, u: AdminUser) {
  dialog.mode = mode;
  dialog.user = u;
  dialog.value = "";
  dialog.roleChecks = Object.fromEntries(
    roleOptions.value.map((r) => [r, u.role_names.includes(r)]),
  );
  dialog.open = true;
}
function closeDialog() {
  dialog.open = false;
  dialog.user = null;
}

async function submitDialog() {
  const u = dialog.user;
  if (!u) return;
  if (dialog.mode === "roles") {
    const next = roleOptions.value.filter((r) => dialog.roleChecks[r]);
    await patchUser(u, { roles: next }, `Rollen für "${u.username}" aktualisiert.`);
  } else if (dialog.mode === "password") {
    if (!dialog.value) return;
    await patchUser(u, { password: dialog.value }, `Passwort für "${u.username}" gesetzt.`);
  } else {
    if (!dialog.value) return;
    await patchUser(u, { pin: dialog.value }, `PIN für "${u.username}" gesetzt.`);
  }
  closeDialog();
}

async function unlockUser(u: AdminUser) {
  await patchUser(u, { unlock: true }, `"${u.username}" entsperrt.`);
}

const editRoles = (u: AdminUser) => openDialog("roles", u);
const resetPassword = (u: AdminUser) => openDialog("password", u);
const resetPin = (u: AdminUser) => openDialog("pin", u);
</script>

<template>
  <div>
    <div class="d-flex justify-content-between align-items-center mb-3">
      <h2 class="h5 mb-0">Nutzer</h2>
      <span class="text-muted small">{{ users.length }} Konten</span>
    </div>

    <div v-if="message" class="alert py-2" :class="`alert-${messageType}`">{{ message }}</div>

    <!-- Create user form -->
    <div class="card mb-4">
      <div class="card-header fw-semibold">Neuen Nutzer anlegen</div>
      <div class="card-body">
        <form @submit.prevent="createUser">
          <div class="row g-3">
            <div class="col-12 col-md-4">
              <label class="form-label small">Benutzername</label>
              <input v-model="form.username" class="form-control form-control-sm" autocomplete="off" />
            </div>
            <div class="col-12 col-md-4">
              <label class="form-label small">Anzeigename</label>
              <input v-model="form.display_name" class="form-control form-control-sm" autocomplete="off" />
            </div>
            <div class="col-12 col-md-4">
              <label class="form-label small">Typ</label>
              <select v-model="form.kind" class="form-select form-select-sm">
                <option value="member">Mitglied</option>
                <option value="bar_staff">Bar-Personal</option>
                <option value="admin">Admin</option>
              </select>
            </div>
            <div class="col-12 col-md-4">
              <label class="form-label small">Passwort</label>
              <input
                v-model="form.password"
                type="password"
                class="form-control form-control-sm"
                autocomplete="new-password"
                placeholder="optional"
              />
            </div>
            <div class="col-12 col-md-4">
              <label class="form-label small">PIN</label>
              <input
                v-model="form.pin"
                inputmode="numeric"
                class="form-control form-control-sm"
                autocomplete="off"
                placeholder="optional"
              />
            </div>
            <div class="col-12 col-md-4 d-flex align-items-end">
              <span class="text-muted small">Passwort und/oder PIN angeben.</span>
            </div>
            <div class="col-12">
              <label class="form-label small d-block">Rollen</label>
              <div class="d-flex flex-wrap gap-3">
                <div v-for="r in roleOptions" :key="r" class="form-check">
                  <input
                    :id="`new-role-${r}`"
                    v-model="form.roles[r]"
                    class="form-check-input"
                    type="checkbox"
                  />
                  <label class="form-check-label small" :for="`new-role-${r}`">{{ r }}</label>
                </div>
              </div>
            </div>
          </div>
          <div class="d-flex justify-content-end mt-3">
            <button class="btn btn-primary btn-sm" type="submit" :disabled="saving">
              {{ saving ? "Legt an …" : "Nutzer anlegen" }}
            </button>
          </div>
        </form>
      </div>
    </div>

    <!-- User table -->
    <p v-if="loading" class="text-muted">Lädt …</p>
    <div v-else class="table-responsive">
      <table class="table table-sm align-middle">
        <thead>
          <tr>
            <th>Benutzer</th>
            <th>Name</th>
            <th>Typ</th>
            <th>Rollen</th>
            <th>Status</th>
            <th class="text-end">Aktionen</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="u in users" :key="u.id" :class="{ 'opacity-50': !u.is_active }">
            <td class="fw-semibold">{{ u.username }}</td>
            <td>{{ u.display_name || "—" }}</td>
            <td>{{ kindLabel[u.kind] ?? u.kind }}</td>
            <td>
              <span v-if="!u.role_names.length" class="text-muted small">—</span>
              <span
                v-for="r in u.role_names"
                :key="r"
                class="badge bg-light text-dark border me-1"
              >{{ r }}</span>
            </td>
            <td>
              <span class="badge" :class="u.is_active ? 'bg-success' : 'bg-secondary'">
                {{ u.is_active ? "aktiv" : "inaktiv" }}
              </span>
            </td>
            <td class="text-end text-nowrap">
              <div class="btn-group btn-group-sm">
                <button
                  class="btn btn-outline-secondary"
                  type="button"
                  :disabled="rowBusy === u.id"
                  @click="toggleActive(u)"
                >
                  {{ u.is_active ? "Deaktivieren" : "Aktivieren" }}
                </button>
                <button
                  class="btn btn-outline-secondary"
                  type="button"
                  :disabled="rowBusy === u.id"
                  @click="editRoles(u)"
                >
                  Rollen
                </button>
                <button
                  class="btn btn-outline-secondary"
                  type="button"
                  :disabled="rowBusy === u.id"
                  @click="resetPassword(u)"
                >
                  Passwort
                </button>
                <button
                  class="btn btn-outline-secondary"
                  type="button"
                  :disabled="rowBusy === u.id"
                  @click="resetPin(u)"
                >
                  PIN
                </button>
                <button
                  v-if="u.is_locked"
                  class="btn btn-warning"
                  type="button"
                  :disabled="rowBusy === u.id"
                  title="Konto ist wegen Fehlversuchen gesperrt"
                  @click="unlockUser(u)"
                >
                  🔒 Entsperren
                </button>
              </div>
            </td>
          </tr>
          <tr v-if="!users.length">
            <td colspan="6" class="text-muted">Keine Nutzer.</td>
          </tr>
        </tbody>
      </table>
    </div>

    <!-- Row-action dialog (roles / password / PIN) -->
    <div v-if="dialog.open" class="sia-modal-backdrop" @click.self="closeDialog">
      <div class="sia-modal" role="dialog" aria-modal="true">
        <form @submit.prevent="submitDialog">
          <div class="d-flex justify-content-between align-items-center border-bottom p-3">
            <strong>{{ dialogTitle }}</strong>
            <button class="btn-close" type="button" aria-label="Schließen" @click="closeDialog"></button>
          </div>
          <div class="p-3">
            <template v-if="dialog.mode === 'roles'">
              <div v-for="r in roleOptions" :key="r" class="form-check">
                <input
                  :id="`role-${r}`"
                  v-model="dialog.roleChecks[r]"
                  class="form-check-input"
                  type="checkbox"
                />
                <label class="form-check-label" :for="`role-${r}`">{{ r }}</label>
              </div>
            </template>
            <template v-else>
              <input
                v-model="dialog.value"
                :type="dialog.mode === 'password' ? 'password' : 'text'"
                :inputmode="dialog.mode === 'pin' ? 'numeric' : undefined"
                :placeholder="dialog.mode === 'pin' ? 'z. B. 4 Ziffern' : 'Neues Passwort'"
                class="form-control"
                autocomplete="new-password"
              />
            </template>
          </div>
          <div class="d-flex justify-content-end gap-2 border-top p-3">
            <button class="btn btn-outline-secondary btn-sm" type="button" @click="closeDialog">
              Abbrechen
            </button>
            <button class="btn btn-primary btn-sm" type="submit">Speichern</button>
          </div>
        </form>
      </div>
    </div>
  </div>
</template>
