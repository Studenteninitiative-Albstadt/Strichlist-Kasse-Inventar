import { createApp } from "vue";
import { createPinia } from "pinia";

import App from "@/App.vue";
import { initTheme } from "@/composables/useTheme";
import router from "@/router";

// Self-hosted brand font (CSP-safe, no CDN) — must load before our SCSS.
import "@fontsource-variable/inter";
import "@/styles/main.scss";
// Bootstrap's JS (bundled with Popper) for dropdowns, modals, etc.
import "bootstrap/dist/js/bootstrap.bundle.min.js";

initTheme(); // before mount — no light/dark flash

const app = createApp(App);
app.use(createPinia());
app.use(router);
app.mount("#app");
