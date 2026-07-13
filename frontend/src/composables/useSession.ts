import { storeToRefs } from "pinia";

import { useAuthStore } from "@/stores/auth";

/** Convenience composable exposing the current session + auth actions. */
export function useSession() {
  const store = useAuthStore();
  const { user, isAuthenticated, roles, ready } = storeToRefs(store);
  return {
    user,
    isAuthenticated,
    roles,
    ready,
    hasRole: store.hasRole,
    login: store.login,
    logout: store.logout,
    hydrate: store.hydrate,
  };
}
