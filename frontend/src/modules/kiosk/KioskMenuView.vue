<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from "vue";
import { useRoute } from "vue-router";

import api from "@/api/client";
import AppLogo from "@/components/AppLogo.vue";

interface MenuProduct {
  id: number;
  name: string;
  price: string | null;
  is_special: boolean;
  sold_out: boolean;
  image: string | null;
}
interface MenuSection {
  name: string;
  products: MenuProduct[];
}
interface MenuResponse {
  event: { name: string; date: string } | null;
  sections: MenuSection[];
  generated_at: string;
}

const ROTATE_MS = 10000;
const REFRESH_MS = 60000;

const route = useRoute();
const key = String(route.query.key ?? "");

const menu = ref<MenuResponse | null>(null);
const error = ref("");
const sectionIndex = ref(0);
const now = ref(new Date());

const clock = computed(() =>
  now.value.toLocaleTimeString("de-DE", { hour: "2-digit", minute: "2-digit" }),
);

async function load() {
  try {
    const { data } = await api.get<MenuResponse>("/catalog/kiosk/menu/", {
      params: { key },
    });
    menu.value = data;
    error.value = "";
    if (sectionIndex.value >= data.sections.length) sectionIndex.value = 0;
  } catch (err: unknown) {
    const status =
      typeof err === "object" && err !== null && "response" in err
        ? (err as { response?: { status?: number } }).response?.status
        : undefined;
    error.value =
      status === 403
        ? "Ungültiger oder widerrufener Kiosk-Schlüssel."
        : "Karte konnte nicht geladen werden.";
  }
}

function rotate() {
  const count = menu.value?.sections.length ?? 0;
  if (count > 1) sectionIndex.value = (sectionIndex.value + 1) % count;
}

let rotateTimer: ReturnType<typeof setInterval> | null = null;
let refreshTimer: ReturnType<typeof setInterval> | null = null;
let clockTimer: ReturnType<typeof setInterval> | null = null;

onMounted(() => {
  load();
  rotateTimer = setInterval(rotate, ROTATE_MS);
  refreshTimer = setInterval(load, REFRESH_MS);
  clockTimer = setInterval(() => (now.value = new Date()), 10000);
});
onBeforeUnmount(() => {
  if (rotateTimer) clearInterval(rotateTimer);
  if (refreshTimer) clearInterval(refreshTimer);
  if (clockTimer) clearInterval(clockTimer);
});

function eur(v: string | null) {
  return v === null ? "—" : Number(v).toFixed(2).replace(".", ",") + " €";
}
function initial(name: string) {
  return name.trim().charAt(0).toUpperCase() || "?";
}
</script>

<template>
  <div class="kiosk">
    <header class="kiosk__header">
      <AppLogo variant="navbar" tone="light" class="kiosk__logo" />
      <div class="kiosk__title">
        {{ menu?.event ? menu.event.name : "Getränkekarte" }}
      </div>
      <div class="kiosk__clock">{{ clock }}</div>
    </header>

    <main class="kiosk__body">
      <div v-if="error" class="kiosk__message">{{ error }}</div>
      <div v-else-if="!menu" class="kiosk__message">Lädt …</div>
      <div v-else-if="!menu.sections.length" class="kiosk__message">
        Aktuell keine Getränke eingetragen.
      </div>

      <!-- Carousel: all sections side by side, the track slides between them -->
      <template v-else>
        <div class="kiosk__viewport">
          <!-- Each slide occupies 88% (86% + margins); 6% offset centers the
               active slide so the neighbours peek in at both edges. -->
          <div
            class="kiosk__track"
            :style="{ transform: `translateX(calc(6% - ${sectionIndex * 88}%))` }"
          >
            <section
              v-for="(s, i) in menu.sections"
              :key="s.name"
              class="kiosk__slide"
              :class="{ 'kiosk__slide--active': i === sectionIndex }"
            >
              <h1 class="kiosk__section-name">{{ s.name }}</h1>
              <div class="kiosk__grid">
                <article
                  v-for="p in s.products"
                  :key="p.id"
                  class="kiosk-card"
                  :class="{
                    'kiosk-card--special': p.is_special,
                    'kiosk-card--out': p.sold_out,
                  }"
                >
                  <div class="kiosk-card__media">
                    <img v-if="p.image" :src="p.image" :alt="p.name" loading="lazy" />
                    <div v-else class="kiosk-card__placeholder">
                      <span>{{ initial(p.name) }}</span>
                    </div>
                    <span v-if="p.is_special" class="kiosk-card__flag">Special</span>
                    <span v-if="p.sold_out" class="kiosk-card__out">AUS</span>
                  </div>
                  <div class="kiosk-card__meta">
                    <span class="kiosk-card__name">{{ p.name }}</span>
                    <span class="kiosk-card__price">{{ eur(p.price) }}</span>
                  </div>
                </article>
              </div>
            </section>
          </div>
        </div>

        <nav v-if="menu.sections.length > 1" class="kiosk__pager" aria-hidden="true">
          <span
            v-for="(s, i) in menu.sections"
            :key="s.name"
            class="kiosk__dot"
            :class="{ 'kiosk__dot--active': i === sectionIndex }"
          ></span>
        </nav>
      </template>
    </main>
  </div>
</template>

<style scoped>
.kiosk {
  min-height: 100vh;
  background:
    radial-gradient(1100px 500px at 85% -10%, rgba(203, 41, 87, 0.22), transparent 60%),
    radial-gradient(900px 500px at -10% 110%, rgba(203, 41, 87, 0.12), transparent 55%),
    var(--sia-dark);
  color: #fff;
  display: flex;
  flex-direction: column;
  padding: 2.5vh 3vw;
  overflow: hidden;
}

/* --- header --- */
.kiosk__header {
  display: flex;
  align-items: center;
  gap: 1.5rem;
  border-bottom: 2px solid var(--sia-accent);
  padding-bottom: 1.2vh;
}
.kiosk__logo {
  height: 5vh;
  min-height: 28px;
}
.kiosk__title {
  font-size: 3.2vh;
  font-weight: 650;
  flex-grow: 1;
}
.kiosk__clock {
  font-size: 2.6vh;
  color: rgba(255, 255, 255, 0.7);
  font-variant-numeric: tabular-nums;
}

/* --- body / carousel --- */
.kiosk__body {
  flex-grow: 1;
  display: flex;
  flex-direction: column;
  justify-content: center;
  min-height: 0;
}

.kiosk__message {
  text-align: center;
  font-size: 3vh;
  color: rgba(255, 255, 255, 0.7);
}

.kiosk__viewport {
  overflow: hidden;
  width: 100%;
}

/* Peek carousel: the active slide sits centered while the neighbours shimmer
   in at both edges — makes it obvious there is more left and right. */
.kiosk__track {
  display: flex;
  width: 100%;
  transition: transform 0.85s cubic-bezier(0.65, 0, 0.35, 1);
  will-change: transform;
}

.kiosk__slide {
  flex: 0 0 86%;
  min-width: 86%;
  margin: 0 1%;
  padding: 3vh 1vw 1vh;
  display: flex;
  flex-direction: column;
  align-items: center;
  opacity: 0.28;
  transform: scale(0.94);
  transition:
    opacity 0.85s ease,
    transform 0.85s cubic-bezier(0.65, 0, 0.35, 1);
}

.kiosk__slide--active {
  opacity: 1;
  transform: scale(1);
}

.kiosk__section-name {
  font-size: 4.2vh;
  font-weight: 700;
  color: var(--sia-accent);
  margin-bottom: 2.5vh;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  text-align: center;
}

.kiosk__grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, clamp(160px, 15vw, 230px));
  gap: 2vh;
  justify-content: center; /* tiles centered on the slide */
  width: 100%;
}

/* --- product cards --- */
.kiosk-card {
  background: rgba(255, 255, 255, 0.06);
  border: 1px solid rgba(255, 255, 255, 0.1);
  border-radius: 1rem;
  overflow: hidden;
  backdrop-filter: blur(4px);
}

.kiosk-card--special {
  border-color: var(--sia-accent);
  box-shadow:
    0 0 22px rgba(203, 41, 87, 0.45),
    inset 0 0 0 1px rgba(203, 41, 87, 0.35);
}

.kiosk-card--out {
  opacity: 0.4;
  filter: grayscale(0.9);
}

.kiosk-card__media {
  position: relative;
  aspect-ratio: 4 / 3;
  overflow: hidden;
}

.kiosk-card__media img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
}

.kiosk-card__placeholder {
  width: 100%;
  height: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
  background: linear-gradient(140deg, rgba(203, 41, 87, 0.55), rgba(203, 41, 87, 0.15) 65%, rgba(255, 255, 255, 0.06));
}
.kiosk-card__placeholder span {
  font-size: 5.5vh;
  font-weight: 750;
  color: rgba(255, 255, 255, 0.85);
}

.kiosk-card__flag {
  position: absolute;
  top: 0.6rem;
  left: 0.6rem;
  background: var(--sia-accent);
  color: #fff;
  font-size: 1.6vh;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  padding: 0.25em 0.7em;
  border-radius: 2em;
  box-shadow: 0 2px 10px rgba(0, 0, 0, 0.4);
}

.kiosk-card__out {
  position: absolute;
  inset: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 3.4vh;
  font-weight: 800;
  letter-spacing: 0.2em;
  color: #fff;
  background: rgba(0, 0, 0, 0.55);
}

.kiosk-card__meta {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 0.6rem;
  padding: 1.4vh 1rem;
}

.kiosk-card__name {
  font-size: 2.2vh;
  font-weight: 600;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.kiosk-card__price {
  font-size: 2.4vh;
  font-weight: 750;
  color: var(--sia-accent);
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
}

/* --- pager dots --- */
.kiosk__pager {
  display: flex;
  gap: 0.7rem;
  justify-content: center;
  margin-top: 3vh;
}
.kiosk__dot {
  width: 1.4vh;
  height: 1.4vh;
  border-radius: 50%;
  background: rgba(255, 255, 255, 0.25);
  transition: background-color 0.3s ease-in-out, transform 0.3s ease-in-out;
}
.kiosk__dot--active {
  background: var(--sia-accent);
  transform: scale(1.25);
}
</style>
