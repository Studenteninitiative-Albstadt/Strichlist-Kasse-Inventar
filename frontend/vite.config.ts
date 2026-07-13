/// <reference types="vitest/config" />
import { fileURLToPath, URL } from "node:url";

import vue from "@vitejs/plugin-vue";
import { defineConfig } from "vite";

// In dev (Docker), the SPA calls /api/* and Vite proxies it to the `backend`
// service. Same-origin in the browser keeps the session-cookie + CSRF flow simple.
export default defineConfig({
  plugins: [vue()],
  test: {
    environment: "happy-dom",
    include: ["src/**/*.test.ts"],
  },
  resolve: {
    alias: {
      "@": fileURLToPath(new URL("./src", import.meta.url)),
    },
  },
  css: {
    preprocessorOptions: {
      scss: {
        // Bootstrap 5.3 still uses @import / global Sass built-ins, which Dart
        // Sass flags as deprecated. quietDeps silences node_modules noise;
        // `import` covers our own main.scss @import lines (Bootstrap can't be
        // consumed via @use yet).
        quietDeps: true,
        silenceDeprecations: ["import"],
      },
    },
  },
  server: {
    host: true,
    port: 5173,
    proxy: {
      "/api": {
        // `backend` is the docker-compose service name.
        target: "http://backend:8000",
        changeOrigin: true,
      },
      // Uploaded media (product images) — Django serves it in dev.
      "/media": {
        target: "http://backend:8000",
        changeOrigin: true,
      },
    },
  },
});
