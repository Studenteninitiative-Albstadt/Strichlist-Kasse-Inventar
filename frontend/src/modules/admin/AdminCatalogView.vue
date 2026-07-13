<script setup lang="ts">
import { computed, onMounted, reactive, ref } from "vue";

import api from "@/api/client";
import KioskLinksPanel from "@/modules/admin/KioskLinksPanel.vue";

type ProductRole = "standard" | "spirit" | "mixer";

interface Category {
  id: number;
  name: string;
  slug: string;
  sort_order: number;
  is_active: boolean;
}

interface Price {
  id: number;
  amount: string;
  valid_from: string;
  valid_to: string | null;
}

interface Product {
  id: number;
  name: string;
  category: number | null;
  role: ProductRole;
  is_special: boolean;
  is_active: boolean;
  container_size_ml: number | null;
  crate_size: number | null;
  serving_size_ml: number | null;
  current_price: string | null;
  image: string | null;
}

const categories = ref<Category[]>([]);
const products = ref<Product[]>([]);
const loading = ref(true);
const message = ref("");
const messageType = ref<"success" | "danger">("success");

const roleLabel: Record<ProductRole, string> = {
  standard: "Standard",
  spirit: "Spirituose",
  mixer: "Filler",
};

const roleOptions: { value: ProductRole; label: string }[] = [
  { value: "standard", label: "Standard" },
  { value: "spirit", label: "Spirituose" },
  { value: "mixer", label: "Filler" },
];

async function loadCategories() {
  const { data } = await api.get<Category[]>("/catalog/admin/categories/");
  categories.value = data;
}
async function loadProducts() {
  const { data } = await api.get<Product[]>("/catalog/admin/products/");
  products.value = data;
}
async function loadAll() {
  loading.value = true;
  try {
    await Promise.all([loadCategories(), loadProducts()]);
  } finally {
    loading.value = false;
  }
}
onMounted(loadAll);

function setMessage(type: "success" | "danger", text: string) {
  messageType.value = type;
  message.value = text;
}

function eur(v: string | number | null): string {
  if (v === null || v === "") return "—";
  return Number(v).toFixed(2).replace(".", ",") + " €";
}

const sortedCategories = computed(() =>
  [...categories.value].sort((a, b) => a.sort_order - b.sort_order || a.name.localeCompare(b.name)),
);

function productsForCategory(categoryId: number | null): Product[] {
  return products.value
    .filter((p) => p.category === categoryId)
    .sort((a, b) => a.name.localeCompare(b.name));
}

const uncategorized = computed(() => productsForCategory(null));

function categoryName(id: number | null): string {
  if (id === null) return "Ohne Kategorie";
  return categories.value.find((c) => c.id === id)?.name ?? "—";
}

/* ---------- Category modal ---------- */
interface CategoryForm {
  id: number | null;
  name: string;
  slug: string;
  sort_order: number;
  is_active: boolean;
}
const catModalOpen = ref(false);
const catSaving = ref(false);
const catForm = reactive<CategoryForm>({
  id: null,
  name: "",
  slug: "",
  sort_order: 0,
  is_active: true,
});

function openNewCategory() {
  catForm.id = null;
  catForm.name = "";
  catForm.slug = "";
  catForm.sort_order = (categories.value.reduce((m, c) => Math.max(m, c.sort_order), 0) || 0) + 1;
  catForm.is_active = true;
  catModalOpen.value = true;
}
function openEditCategory(c: Category) {
  catForm.id = c.id;
  catForm.name = c.name;
  catForm.slug = c.slug;
  catForm.sort_order = c.sort_order;
  catForm.is_active = c.is_active;
  catModalOpen.value = true;
}
function slugify(s: string): string {
  return s
    .toLowerCase()
    .replace(/ä/g, "ae")
    .replace(/ö/g, "oe")
    .replace(/ü/g, "ue")
    .replace(/ß/g, "ss")
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "");
}
async function saveCategory() {
  if (!catForm.name.trim()) {
    setMessage("danger", "Name darf nicht leer sein.");
    return;
  }
  catSaving.value = true;
  const payload = {
    name: catForm.name.trim(),
    slug: catForm.slug.trim() || slugify(catForm.name),
    sort_order: Number(catForm.sort_order) || 0,
    is_active: catForm.is_active,
  };
  try {
    if (catForm.id === null) {
      await api.post("/catalog/admin/categories/", payload);
      setMessage("success", "Kategorie angelegt.");
    } else {
      await api.patch(`/catalog/admin/categories/${catForm.id}/`, payload);
      setMessage("success", "Kategorie gespeichert.");
    }
    catModalOpen.value = false;
    await loadCategories();
  } catch {
    setMessage("danger", "Speichern der Kategorie fehlgeschlagen.");
  } finally {
    catSaving.value = false;
  }
}
async function deleteCategory(c: Category) {
  if (!window.confirm(`Kategorie "${c.name}" wirklich löschen?`)) return;
  try {
    await api.delete(`/catalog/admin/categories/${c.id}/`);
    setMessage("success", "Kategorie gelöscht.");
    await Promise.all([loadCategories(), loadProducts()]);
  } catch {
    setMessage("danger", "Löschen fehlgeschlagen (evtl. noch Getränke zugeordnet).");
  }
}

/* ---------- Product modal ---------- */
interface ProductForm {
  id: number | null;
  name: string;
  category: number | null;
  role: ProductRole;
  is_special: boolean;
  is_active: boolean;
  container_size_ml: number | null;
  crate_size: number | null;
  serving_size_ml: number | null;
}
const prodModalOpen = ref(false);
const prodSaving = ref(false);
const prodImage = ref<File | null>(null);
const prodImageInput = ref<HTMLInputElement | null>(null);
const prodForm = reactive<ProductForm>({
  id: null,
  name: "",
  category: null,
  role: "standard",
  is_special: false,
  is_active: true,
  container_size_ml: null,
  crate_size: null,
  serving_size_ml: null,
});

function openNewProduct() {
  prodForm.id = null;
  prodForm.name = "";
  prodForm.category = sortedCategories.value[0]?.id ?? null;
  prodForm.role = "standard";
  prodForm.is_special = false;
  prodForm.is_active = true;
  prodForm.container_size_ml = null;
  prodForm.crate_size = null;
  prodForm.serving_size_ml = null;
  prodImage.value = null;
  if (prodImageInput.value) prodImageInput.value.value = "";
  prodModalOpen.value = true;
}
function openEditProduct(p: Product) {
  prodForm.id = p.id;
  prodForm.name = p.name;
  prodForm.category = p.category;
  prodForm.role = p.role;
  prodForm.is_special = p.is_special;
  prodForm.is_active = p.is_active;
  prodForm.container_size_ml = p.container_size_ml;
  prodForm.crate_size = p.crate_size;
  prodForm.serving_size_ml = p.serving_size_ml;
  prodImage.value = null;
  if (prodImageInput.value) prodImageInput.value.value = "";
  prodModalOpen.value = true;
}
function onImage(e: Event) {
  const input = e.target as HTMLInputElement;
  prodImage.value = input.files?.[0] ?? null;
}
async function saveProduct() {
  if (!prodForm.name.trim()) {
    setMessage("danger", "Name darf nicht leer sein.");
    return;
  }
  prodSaving.value = true;
  const fd = new FormData();
  fd.append("name", prodForm.name.trim());
  if (prodForm.category !== null) fd.append("category", String(prodForm.category));
  fd.append("role", prodForm.role);
  fd.append("is_special", prodForm.is_special ? "true" : "false");
  fd.append("is_active", prodForm.is_active ? "true" : "false");
  if (prodForm.container_size_ml) fd.append("container_size_ml", String(prodForm.container_size_ml));
  if (prodForm.crate_size) fd.append("crate_size", String(prodForm.crate_size));
  if (prodForm.serving_size_ml) fd.append("serving_size_ml", String(prodForm.serving_size_ml));
  if (prodImage.value) fd.append("image", prodImage.value);
  try {
    if (prodForm.id === null) {
      await api.post("/catalog/admin/products/", fd);
      setMessage("success", "Getränk angelegt.");
    } else {
      await api.patch(`/catalog/admin/products/${prodForm.id}/`, fd);
      setMessage("success", "Getränk gespeichert.");
    }
    prodModalOpen.value = false;
    await loadProducts();
  } catch {
    setMessage("danger", "Speichern des Getränks fehlgeschlagen.");
  } finally {
    prodSaving.value = false;
  }
}
async function deleteProduct(p: Product) {
  if (!window.confirm(`Getränk "${p.name}" wirklich löschen?`)) return;
  try {
    await api.delete(`/catalog/admin/products/${p.id}/`);
    setMessage("success", "Getränk gelöscht.");
    await loadProducts();
  } catch {
    setMessage("danger", "Löschen fehlgeschlagen.");
  }
}

/* ---------- Price modal ---------- */
const priceModalOpen = ref(false);
const priceSaving = ref(false);
const priceHistoryLoading = ref(false);
const priceProduct = ref<Product | null>(null);
const priceHistory = ref<Price[]>([]);
const priceInput = ref("");

async function openPrice(p: Product) {
  priceProduct.value = p;
  priceInput.value = p.current_price ? Number(p.current_price).toFixed(2) : "";
  priceHistory.value = [];
  priceModalOpen.value = true;
  priceHistoryLoading.value = true;
  try {
    const { data } = await api.get<Price[]>(`/catalog/admin/products/${p.id}/prices/`);
    priceHistory.value = data;
  } catch {
    setMessage("danger", "Preisverlauf konnte nicht geladen werden.");
  } finally {
    priceHistoryLoading.value = false;
  }
}
async function savePrice() {
  if (!priceProduct.value) return;
  const amount = Number(priceInput.value.replace(",", "."));
  if (Number.isNaN(amount) || amount < 0) {
    setMessage("danger", "Bitte einen gültigen Preis eingeben.");
    return;
  }
  priceSaving.value = true;
  try {
    await api.post(`/catalog/admin/products/${priceProduct.value.id}/prices/`, {
      amount: amount.toFixed(2),
    });
    setMessage("success", `Neuer Preis für "${priceProduct.value.name}" gesetzt.`);
    priceModalOpen.value = false;
    await loadProducts();
  } catch {
    setMessage("danger", "Preis konnte nicht gespeichert werden.");
  } finally {
    priceSaving.value = false;
  }
}

function fmtDate(s: string | null): string {
  if (!s) return "—";
  return new Date(s).toLocaleString("de-DE", { dateStyle: "short", timeStyle: "short" });
}
</script>

<template>
  <div>
    <div class="d-flex flex-wrap justify-content-between align-items-center mb-3 gap-2">
      <h2 class="h5 mb-0">Getränke &amp; Kategorien</h2>
      <div class="d-flex gap-2">
        <button class="btn btn-outline-secondary btn-sm" type="button" @click="openNewCategory">
          + Kategorie
        </button>
        <button class="btn btn-primary btn-sm" type="button" @click="openNewProduct">
          + Getränk
        </button>
      </div>
    </div>

    <div v-if="message" class="alert py-2" :class="`alert-${messageType}`">{{ message }}</div>

    <p v-if="loading" class="text-muted">Lädt …</p>

    <template v-else>
      <!-- Grouped by category -->
      <div
        v-for="cat in sortedCategories"
        :key="cat.id"
        class="card mb-3"
        :class="{ 'opacity-75': !cat.is_active }"
      >
        <div class="card-header d-flex flex-wrap justify-content-between align-items-center gap-2">
          <div class="d-flex align-items-center gap-2">
            <span class="fw-semibold">{{ cat.name }}</span>
            <span class="badge bg-light text-dark">#{{ cat.sort_order }}</span>
            <span v-if="!cat.is_active" class="badge bg-secondary">inaktiv</span>
            <span class="text-muted small">{{ productsForCategory(cat.id).length }} Getränke</span>
          </div>
          <div class="btn-group btn-group-sm">
            <button class="btn btn-outline-secondary" type="button" @click="openEditCategory(cat)">
              Bearbeiten
            </button>
            <button class="btn btn-outline-danger" type="button" @click="deleteCategory(cat)">
              Löschen
            </button>
          </div>
        </div>
        <div class="card-body p-0">
          <table class="table table-sm align-middle mb-0">
            <thead>
              <tr>
                <th>Getränk</th>
                <th>Rolle</th>
                <th class="text-center">Special</th>
                <th class="text-center">Aktiv</th>
                <th class="text-end">Preis</th>
                <th class="text-end"></th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="p in productsForCategory(cat.id)"
                :key="p.id"
                :class="{ 'opacity-50': !p.is_active }"
              >
                <td>{{ p.name }}</td>
                <td>{{ roleLabel[p.role] }}</td>
                <td class="text-center">
                  <span v-if="p.is_special" class="badge badge-sia">
                    Special
                  </span>
                  <span v-else class="text-muted">—</span>
                </td>
                <td class="text-center">
                  <span v-if="p.is_active" class="badge bg-success">aktiv</span>
                  <span v-else class="badge bg-secondary">inaktiv</span>
                </td>
                <td class="text-end fw-semibold">{{ eur(p.current_price) }}</td>
                <td class="text-end">
                  <div class="btn-group btn-group-sm">
                    <button class="btn btn-outline-secondary" type="button" @click="openPrice(p)">
                      Preis
                    </button>
                    <button class="btn btn-outline-secondary" type="button" @click="openEditProduct(p)">
                      Bearbeiten
                    </button>
                    <button class="btn btn-outline-danger" type="button" @click="deleteProduct(p)">
                      Löschen
                    </button>
                  </div>
                </td>
              </tr>
              <tr v-if="!productsForCategory(cat.id).length">
                <td colspan="6" class="text-muted small">Keine Getränke in dieser Kategorie.</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>

      <!-- Uncategorized products -->
      <div v-if="uncategorized.length" class="card mb-3">
        <div class="card-header fw-semibold">Ohne Kategorie</div>
        <div class="card-body p-0">
          <table class="table table-sm align-middle mb-0">
            <thead>
              <tr>
                <th>Getränk</th>
                <th>Rolle</th>
                <th class="text-center">Special</th>
                <th class="text-center">Aktiv</th>
                <th class="text-end">Preis</th>
                <th class="text-end"></th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="p in uncategorized" :key="p.id" :class="{ 'opacity-50': !p.is_active }">
                <td>{{ p.name }}</td>
                <td>{{ roleLabel[p.role] }}</td>
                <td class="text-center">
                  <span v-if="p.is_special" class="badge badge-sia">
                    Special
                  </span>
                  <span v-else class="text-muted">—</span>
                </td>
                <td class="text-center">
                  <span v-if="p.is_active" class="badge bg-success">aktiv</span>
                  <span v-else class="badge bg-secondary">inaktiv</span>
                </td>
                <td class="text-end fw-semibold">{{ eur(p.current_price) }}</td>
                <td class="text-end">
                  <div class="btn-group btn-group-sm">
                    <button class="btn btn-outline-secondary" type="button" @click="openPrice(p)">
                      Preis
                    </button>
                    <button class="btn btn-outline-secondary" type="button" @click="openEditProduct(p)">
                      Bearbeiten
                    </button>
                    <button class="btn btn-outline-danger" type="button" @click="deleteProduct(p)">
                      Löschen
                    </button>
                  </div>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>

      <p v-if="!categories.length && !products.length" class="text-muted">
        Noch keine Kategorien oder Getränke angelegt.
      </p>
    </template>

    <!-- Category modal -->
    <div v-if="catModalOpen" class="modal-backdrop-custom" @click.self="catModalOpen = false">
      <div class="modal-dialog-custom card shadow">
        <div class="card-header fw-semibold">
          {{ catForm.id === null ? "Neue Kategorie" : "Kategorie bearbeiten" }}
        </div>
        <div class="card-body">
          <div class="mb-2">
            <label class="form-label small mb-1">Name</label>
            <input v-model="catForm.name" class="form-control form-control-sm" type="text" />
          </div>
          <div class="mb-2">
            <label class="form-label small mb-1">Slug</label>
            <input
              v-model="catForm.slug"
              class="form-control form-control-sm"
              type="text"
              :placeholder="slugify(catForm.name) || 'wird automatisch erzeugt'"
            />
          </div>
          <div class="mb-2">
            <label class="form-label small mb-1">Sortierung</label>
            <input v-model.number="catForm.sort_order" class="form-control form-control-sm" type="number" />
          </div>
          <div class="form-check">
            <input
              id="cat-active"
              v-model="catForm.is_active"
              class="form-check-input"
              type="checkbox"
            />
            <label class="form-check-label small" for="cat-active">Aktiv</label>
          </div>
        </div>
        <div class="card-footer d-flex justify-content-end gap-2">
          <button class="btn btn-outline-secondary btn-sm" type="button" @click="catModalOpen = false">
            Abbrechen
          </button>
          <button class="btn btn-primary btn-sm" type="button" :disabled="catSaving" @click="saveCategory">
            {{ catSaving ? "Speichert …" : "Speichern" }}
          </button>
        </div>
      </div>
    </div>

    <!-- Product modal -->
    <div v-if="prodModalOpen" class="modal-backdrop-custom" @click.self="prodModalOpen = false">
      <div class="modal-dialog-custom card shadow">
        <div class="card-header fw-semibold">
          {{ prodForm.id === null ? "Neues Getränk" : "Getränk bearbeiten" }}
        </div>
        <div class="card-body">
          <div class="mb-2">
            <label class="form-label small mb-1">Name</label>
            <input v-model="prodForm.name" class="form-control form-control-sm" type="text" />
          </div>
          <div class="mb-2">
            <label class="form-label small mb-1">Kategorie</label>
            <select v-model="prodForm.category" class="form-select form-select-sm">
              <option :value="null">Ohne Kategorie</option>
              <option v-for="c in sortedCategories" :key="c.id" :value="c.id">{{ c.name }}</option>
            </select>
          </div>
          <div class="mb-2">
            <label class="form-label small mb-1">Rolle</label>
            <select v-model="prodForm.role" class="form-select form-select-sm">
              <option v-for="r in roleOptions" :key="r.value" :value="r.value">{{ r.label }}</option>
            </select>
          </div>
          <div class="row g-2 mb-2">
            <div class="col-4">
              <label class="form-label small mb-1">Flaschengröße (ml)</label>
              <input
                v-model.number="prodForm.container_size_ml"
                class="form-control form-control-sm"
                type="number"
                min="0"
                placeholder="z. B. 500"
              />
            </div>
            <div class="col-4">
              <label class="form-label small mb-1">Fl. / Kiste</label>
              <input
                v-model.number="prodForm.crate_size"
                class="form-control form-control-sm"
                type="number"
                min="0"
                placeholder="z. B. 20"
              />
            </div>
            <div class="col-4">
              <label class="form-label small mb-1">VK-Portion (ml)</label>
              <input
                v-model.number="prodForm.serving_size_ml"
                class="form-control form-control-sm"
                type="number"
                min="0"
                placeholder="leer = Flasche"
              />
            </div>
          </div>
          <div class="mb-2">
            <label class="form-label small mb-1">Bild (optional)</label>
            <input
              ref="prodImageInput"
              class="form-control form-control-sm"
              type="file"
              accept="image/*"
              @change="onImage"
            />
          </div>
          <div class="form-check">
            <input
              id="prod-special"
              v-model="prodForm.is_special"
              class="form-check-input"
              type="checkbox"
            />
            <label class="form-check-label small" for="prod-special">Special</label>
          </div>
          <div class="form-check">
            <input
              id="prod-active"
              v-model="prodForm.is_active"
              class="form-check-input"
              type="checkbox"
            />
            <label class="form-check-label small" for="prod-active">Aktiv</label>
          </div>
        </div>
        <div class="card-footer d-flex justify-content-end gap-2">
          <button class="btn btn-outline-secondary btn-sm" type="button" @click="prodModalOpen = false">
            Abbrechen
          </button>
          <button class="btn btn-primary btn-sm" type="button" :disabled="prodSaving" @click="saveProduct">
            {{ prodSaving ? "Speichert …" : "Speichern" }}
          </button>
        </div>
      </div>
    </div>

    <!-- Price modal -->
    <div v-if="priceModalOpen" class="modal-backdrop-custom" @click.self="priceModalOpen = false">
      <div class="modal-dialog-custom card shadow">
        <div class="card-header fw-semibold">
          Preis · {{ priceProduct?.name }}
        </div>
        <div class="card-body">
          <p class="small text-muted mb-2">
            Aktueller Preis: <strong>{{ eur(priceProduct?.current_price ?? null) }}</strong>
          </p>
          <div class="mb-3">
            <label class="form-label small mb-1">Neuer Preis (€)</label>
            <div class="input-group input-group-sm">
              <input
                v-model="priceInput"
                class="form-control text-end"
                type="text"
                inputmode="decimal"
                placeholder="z. B. 3,50"
                @keyup.enter="savePrice"
              />
              <span class="input-group-text">€</span>
            </div>
            <div class="form-text">
              Der bisherige Preis wird automatisch beendet und der neue ab jetzt gültig.
            </div>
          </div>

          <div class="small fw-semibold mb-1">Preisverlauf</div>
          <p v-if="priceHistoryLoading" class="text-muted small mb-0">Lädt …</p>
          <p v-else-if="!priceHistory.length" class="text-muted small mb-0">
            Noch kein Preis hinterlegt.
          </p>
          <ul v-else class="list-unstyled mb-0 small">
            <li
              v-for="ph in priceHistory"
              :key="ph.id"
              class="d-flex justify-content-between border-bottom py-1"
            >
              <span>
                <strong>{{ eur(ph.amount) }}</strong>
                <span v-if="!ph.valid_to" class="badge bg-success ms-2">aktuell</span>
              </span>
              <span class="text-muted text-nowrap">
                {{ fmtDate(ph.valid_from) }} – {{ ph.valid_to ? fmtDate(ph.valid_to) : "offen" }}
              </span>
            </li>
          </ul>
        </div>
        <div class="card-footer d-flex justify-content-end gap-2">
          <button class="btn btn-outline-secondary btn-sm" type="button" @click="priceModalOpen = false">
            Schließen
          </button>
          <button class="btn btn-primary btn-sm" type="button" :disabled="priceSaving" @click="savePrice">
            {{ priceSaving ? "Speichert …" : "Neuen Preis setzen" }}
          </button>
        </div>
      </div>
    </div>

    <KioskLinksPanel />
  </div>
</template>

<style scoped>
.modal-backdrop-custom {
  position: fixed;
  inset: 0;
  background: rgba(0, 0, 0, 0.4);
  display: flex;
  align-items: flex-start;
  justify-content: center;
  padding: 4rem 1rem 1rem;
  z-index: 1050;
  overflow-y: auto;
}
.modal-dialog-custom {
  width: 100%;
  max-width: 28rem;
}
</style>
