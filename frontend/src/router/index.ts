import { createRouter, createWebHistory } from "vue-router";

import { homeRouteNameForUser, useAuthStore } from "@/stores/auth";

const router = createRouter({
  history: createWebHistory(),
  routes: [
    {
      path: "/login",
      component: () => import("@/layouts/AuthLayout.vue"),
      children: [
        {
          path: "",
          name: "login",
          component: () => import("@/modules/auth/LoginView.vue"),
          meta: { public: true },
        },
      ],
    },
    {
      path: "/",
      component: () => import("@/layouts/AppLayout.vue"),
      children: [
        { path: "", name: "home", redirect: { name: "login" } },
        {
          path: "bar",
          name: "bar",
          component: () => import("@/modules/bar/BarHomeView.vue"),
          meta: { requiresRole: "Bar" },
        },
        {
          path: "member",
          name: "member",
          component: () => import("@/modules/member/MemberHomeView.vue"),
          meta: { requiresRole: "Mitglied" },
        },
        {
          path: "admin",
          name: "admin",
          component: () => import("@/modules/admin/AdminHomeView.vue"),
          meta: { requiresRole: "Admin" },
        },
      ],
    },
    {
      // Kiosk drinks menu for wall screens — token-gated via ?key=… (no session).
      path: "/karte",
      name: "karte",
      component: () => import("@/modules/kiosk/KioskMenuView.vue"),
      meta: { public: true },
    },
    {
      path: "/impressum",
      name: "impressum",
      component: () => import("@/modules/legal/ImpressumView.vue"),
      meta: { public: true },
    },
    {
      path: "/datenschutz",
      name: "datenschutz",
      component: () => import("@/modules/legal/DatenschutzView.vue"),
      meta: { public: true },
    },
    { path: "/:pathMatch(.*)*", redirect: { name: "home" } },
  ],
});

// Global guard: hydrate session once, then enforce auth + role.
router.beforeEach(async (to) => {
  const auth = useAuthStore();
  if (!auth.ready) {
    await auth.hydrate();
  }

  const isPublic = to.meta.public === true;

  if (!auth.isAuthenticated) {
    return isPublic ? true : { name: "login" };
  }

  // Authenticated users get bounced away from the login / landing routes,
  // but may still open the public legal pages.
  if (to.name === "login" || to.name === "home") {
    return { name: homeRouteNameForUser(auth.user) };
  }

  const requiredRole = to.meta.requiresRole as string | undefined;
  if (requiredRole && !auth.hasRole(requiredRole)) {
    return { name: homeRouteNameForUser(auth.user) };
  }

  return true;
});

export default router;
