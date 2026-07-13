<script setup lang="ts">
import { computed, onMounted, ref } from "vue";

import api from "@/api/client";
import BarOrderHistoryPanel from "@/modules/bar/BarOrderHistoryPanel.vue";

interface Category {
  id: number;
  name: string;
  slug: string;
  sort_order: number;
}
interface Product {
  id: number;
  name: string;
  category: number;
  role: string;
  is_special: boolean;
  price: string | null;
  image: string | null;
}
interface CartLine {
  key: string;
  label: string;
  unitPrice: number;
  quantity: number;
  productId?: number;
  spiritId?: number;
  mixerId?: number;
  isWildcard?: boolean;
}

const categories = ref<Category[]>([]);
const products = ref<Product[]>([]);
const activeIndex = ref(0);
const cart = ref<CartLine[]>([]);
const loading = ref(true);
const submitting = ref(false);
const message = ref("");
const messageType = ref<"success" | "danger">("success");
const pendingSpirit = ref<Product | null>(null);

const activeCategory = computed(() => categories.value[activeIndex.value] ?? null);
const visibleProducts = computed(() =>
  products.value.filter((p) => p.category === activeCategory.value?.id),
);
const isLongdrink = computed(() => activeCategory.value?.slug === "longdrinks");
const mixers = computed(() => {
  const soft = categories.value.find((c) => c.slug === "softdrinks");
  return soft ? products.value.filter((p) => p.category === soft.id) : [];
});
const total = computed(() =>
  cart.value.reduce((s, l) => s + l.unitPrice * l.quantity, 0),
);

async function load() {
  loading.value = true;
  try {
    const [c, p] = await Promise.all([
      api.get<Category[]>("/catalog/categories/"),
      api.get<Product[]>("/catalog/products/"),
    ]);
    categories.value = c.data;
    products.value = p.data;
  } finally {
    loading.value = false;
  }
}
onMounted(load);

function selectCategory(i: number) {
  activeIndex.value = i;
  pendingSpirit.value = null;
}
function next() {
  if (activeIndex.value < categories.value.length - 1) selectCategory(activeIndex.value + 1);
}
function prev() {
  if (activeIndex.value > 0) selectCategory(activeIndex.value - 1);
}

function onTile(p: Product) {
  if (isLongdrink.value) {
    pendingSpirit.value = p; // open mixer chooser
    return;
  }
  pushLine({
    key: `p${p.id}`,
    label: p.name,
    unitPrice: Number(p.price ?? 0),
    quantity: 1,
    productId: p.id,
  });
}
function chooseMixer(m: Product) {
  const s = pendingSpirit.value!;
  pushLine({
    key: `l${s.id}-${m.id}`,
    label: `${s.name} + ${m.name}`,
    unitPrice: Number(s.price ?? 0),
    quantity: 1,
    spiritId: s.id,
    mixerId: m.id,
  });
  pendingSpirit.value = null;
}
function pushLine(line: CartLine) {
  const ex = cart.value.find((l) => l.key === line.key);
  if (ex) ex.quantity += 1;
  else cart.value.push(line);
}
function inc(l: CartLine) {
  l.quantity += 1;
}
function dec(l: CartLine) {
  l.quantity -= 1;
  if (l.quantity <= 0) removeLine(l);
}
function removeLine(l: CartLine) {
  cart.value = cart.value.filter((x) => x !== l);
}
function undo() {
  cart.value.pop();
}
function clearCart() {
  cart.value = [];
}

// Wildcard dialog (touch-friendly — no window.prompt on a POS tablet).
const wildcardOpen = ref(false);
const wildcardName = ref("");
const wildcardPrice = ref("");

function addWildcard() {
  wildcardName.value = "";
  wildcardPrice.value = "";
  wildcardOpen.value = true;
}
function submitWildcard() {
  const name = wildcardName.value.trim();
  const price = Number(wildcardPrice.value.replace(",", "."));
  if (!name || !price || price <= 0) return;
  pushLine({ key: `w${name}-${price}`, label: name, unitPrice: price, quantity: 1, isWildcard: true });
  wildcardOpen.value = false;
}

async function submit() {
  if (!cart.value.length) return;
  submitting.value = true;
  message.value = "";
  try {
    const lines = cart.value.map((l) => ({
      product_id: l.productId,
      spirit_id: l.spiritId,
      mixer_id: l.mixerId,
      is_wildcard: !!l.isWildcard,
      label: l.label,
      quantity: l.quantity,
      unit_price: l.isWildcard ? l.unitPrice : undefined,
    }));
    const { data } = await api.post<{ total: string }>("/bar/orders/", { lines });
    messageType.value = "success";
    message.value = `Bestellung gebucht: ${eur(Number(data.total))}`;
    clearCart();
  } catch {
    messageType.value = "danger";
    message.value = "Fehler beim Buchen der Bestellung.";
  } finally {
    submitting.value = false;
  }
}

function eur(n: number) {
  return n.toFixed(2).replace(".", ",") + " €";
}

// --- swipe between categories (touch) ---
let touchStartX = 0;
function onTouchStart(e: TouchEvent) {
  touchStartX = e.changedTouches[0].clientX;
}
function onTouchEnd(e: TouchEvent) {
  const dx = e.changedTouches[0].clientX - touchStartX;
  if (Math.abs(dx) > 50) {
    if (dx < 0) next();
    else prev();
  }
}
</script>

<template>
  <div>
    <div class="d-flex align-items-center justify-content-between mb-2">
      <h1 class="h3 mb-0">Bar-Betrieb</h1>
      <button class="btn btn-outline-secondary btn-sm" type="button" @click="addWildcard">
        + Sonstiges (Wildcard)
      </button>
    </div>

    <div v-if="message" class="alert py-2" :class="`alert-${messageType}`">{{ message }}</div>

    <div v-if="loading" class="text-muted">Lädt Katalog …</div>

    <div v-else class="row g-3">
      <!-- Tiles + swipeable categories -->
      <div class="col-12 col-lg-8">
        <!-- Category pills (swipe target is the area below) -->
        <div class="d-flex align-items-center gap-2 mb-3">
          <button class="btn btn-sm btn-light border" type="button" :disabled="activeIndex === 0" @click="prev">‹</button>
          <div class="sia-tabs flex-grow-1">
            <button
              v-for="(c, i) in categories"
              :key="c.id"
              type="button"
              class="btn btn-sm sia-tab"
              :class="i === activeIndex ? 'btn-primary' : 'btn-outline-secondary'"
              @click="selectCategory(i)"
            >
              {{ c.name }}
            </button>
          </div>
          <button
            class="btn btn-sm btn-light border"
            type="button"
            :disabled="activeIndex === categories.length - 1"
            @click="next"
          >
            ›
          </button>
        </div>

        <!-- Swipeable tile area -->
        <div class="sia-swipe" @touchstart.passive="onTouchStart" @touchend.passive="onTouchEnd">
          <!-- Mixer chooser for longdrinks -->
          <div v-if="pendingSpirit" class="card mb-3">
            <div class="card-body">
              <div class="d-flex justify-content-between align-items-center mb-2">
                <strong>{{ pendingSpirit.name }}</strong> + Softdrink wählen
                <button class="btn-close" type="button" @click="pendingSpirit = null"></button>
              </div>
              <div class="row row-cols-2 row-cols-md-4 g-2">
                <div v-for="m in mixers" :key="m.id" class="col">
                  <button class="sia-tile w-100" type="button" @click="chooseMixer(m)">
                    <span class="small">{{ m.name }}</span>
                  </button>
                </div>
              </div>
            </div>
          </div>

          <div v-else class="row row-cols-2 row-cols-md-3 row-cols-xl-4 g-3">
            <div v-for="p in visibleProducts" :key="p.id" class="col">
              <button class="sia-tile w-100" type="button" @click="onTile(p)">
                <span class="fw-semibold text-center">{{ p.name }}</span>
                <span class="text-muted small">
                  {{ p.price ? eur(Number(p.price)) : "—" }}
                  <span v-if="isLongdrink"> · + Softdrink</span>
                </span>
              </button>
            </div>
            <div v-if="!visibleProducts.length" class="col-12 text-muted">
              Keine Produkte in dieser Kategorie.
            </div>
          </div>
        </div>
      </div>

      <!-- Cart -->
      <div class="col-12 col-lg-4">
        <div class="card position-sticky" style="top: 1rem">
          <div class="card-header fw-semibold d-flex justify-content-between">
            <span>Warenkorb</span>
            <button v-if="cart.length" class="btn btn-link btn-sm p-0 text-decoration-none" type="button" @click="undo">
              Undo
            </button>
          </div>
          <div class="card-body">
            <p v-if="!cart.length" class="text-muted small mb-0">Noch nichts gewählt.</p>
            <ul v-else class="list-unstyled mb-3">
              <li v-for="l in cart" :key="l.key" class="d-flex align-items-center justify-content-between mb-2">
                <div class="me-2">
                  <div class="small fw-semibold">{{ l.label }}</div>
                  <div class="text-muted small">{{ eur(l.unitPrice) }}</div>
                </div>
                <div class="d-flex align-items-center gap-1">
                  <button class="btn btn-sm btn-outline-secondary" type="button" @click="dec(l)">−</button>
                  <span class="px-1">{{ l.quantity }}</span>
                  <button class="btn btn-sm btn-outline-secondary" type="button" @click="inc(l)">+</button>
                </div>
              </li>
            </ul>

            <div class="d-flex justify-content-between border-top pt-2 mb-3">
              <span class="fw-semibold">Summe</span>
              <span class="fw-semibold">{{ eur(total) }}</span>
            </div>

            <div class="d-grid gap-2">
              <button
                class="btn btn-primary"
                type="button"
                :disabled="!cart.length || submitting"
                @click="submit"
              >
                {{ submitting ? "Bucht …" : "Bestellung buchen" }}
              </button>
              <button class="btn btn-outline-secondary btn-sm" type="button" :disabled="!cart.length" @click="clearCart">
                Leeren
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>

    <BarOrderHistoryPanel class="mt-4" />

    <!-- Wildcard dialog -->
    <div v-if="wildcardOpen" class="sia-modal-backdrop" @click.self="wildcardOpen = false">
      <div class="sia-modal" role="dialog" aria-modal="true">
        <form @submit.prevent="submitWildcard">
          <div class="d-flex justify-content-between align-items-center border-bottom p-3">
            <strong>Sonstiges Getränk</strong>
            <button class="btn-close" type="button" aria-label="Schließen" @click="wildcardOpen = false"></button>
          </div>
          <div class="p-3">
            <div class="mb-3">
              <label class="form-label small" for="wc-name">Bezeichnung</label>
              <input id="wc-name" v-model="wildcardName" class="form-control" autocomplete="off" />
            </div>
            <div>
              <label class="form-label small" for="wc-price">Preis in €</label>
              <input
                id="wc-price"
                v-model="wildcardPrice"
                class="form-control"
                inputmode="decimal"
                placeholder="z. B. 3,50"
              />
            </div>
          </div>
          <div class="d-flex justify-content-end gap-2 border-top p-3">
            <button class="btn btn-outline-secondary btn-sm" type="button" @click="wildcardOpen = false">
              Abbrechen
            </button>
            <button class="btn btn-primary btn-sm" type="submit">In den Warenkorb</button>
          </div>
        </form>
      </div>
    </div>
  </div>
</template>

<style scoped>
.sia-tabs {
  display: flex;
  gap: 0.5rem;
  overflow-x: auto;
  scroll-snap-type: x mandatory;
  -webkit-overflow-scrolling: touch;
}
.sia-tab {
  white-space: nowrap;
  scroll-snap-align: start;
}
.sia-swipe {
  touch-action: pan-y;
  min-height: 12rem;
}
/* .sia-tile lives in styles/_theme.scss (single source of truth). */
</style>
