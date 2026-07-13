import { computed, ref } from "vue";
import { defineStore } from "pinia";

import { authApi, isTotpChallenge, type MeResponse } from "@/api/auth";

export interface SessionUser {
  id: number;
  username: string;
  displayName: string;
  kind: string;
  roles: string[];
  isSuperuser: boolean;
}

/**
 * Auth store — single source of truth for identity.
 * Session-based: hydrated from GET /api/auth/me/ (httpOnly cookie). A user may
 * hold several roles (groups); `hasRole` also passes for superusers.
 */
export const useAuthStore = defineStore("auth", () => {
  const user = ref<SessionUser | null>(null);
  const ready = ref(false); // true once the first hydrate() completed

  const isAuthenticated = computed(() => user.value !== null);
  const roles = computed(() => user.value?.roles ?? []);

  function hasRole(name: string): boolean {
    return (
      !!user.value && (user.value.isSuperuser || user.value.roles.includes(name))
    );
  }

  function setFromMe(d: MeResponse) {
    user.value = {
      id: d.id,
      username: d.username,
      displayName: d.display_name || d.username,
      kind: d.kind,
      roles: d.role_names ?? [],
      isSuperuser: d.is_superuser,
    };
  }

  async function hydrate() {
    try {
      const { data } = await authApi.me();
      setFromMe(data);
    } catch {
      user.value = null;
    } finally {
      ready.value = true;
    }
  }

  async function login(
    username: string,
    secret: string,
    opts?: { otp?: string; rememberDevice?: boolean },
  ): Promise<"ok" | "totp_required"> {
    const { data } = await authApi.login(username, secret, opts);
    if (isTotpChallenge(data)) return "totp_required";
    setFromMe(data);
    return "ok";
  }

  async function logout() {
    try {
      await authApi.logout();
    } finally {
      user.value = null;
    }
  }

  return { user, ready, isAuthenticated, roles, hasRole, hydrate, login, logout };
});

/** The route a user should land on, by role priority. */
export function homeRouteNameForUser(
  u: { roles: string[]; isSuperuser: boolean; kind?: string } | null,
): string {
  if (!u) return "login";
  const has = (r: string) => u.isSuperuser || u.roles.includes(r);
  // Role groups take priority; fall back to the account `kind` so a freshly
  // created user without a group still lands somewhere sensible.
  if (has("Admin") || u.kind === "admin") return "admin";
  if (has("Bar") || u.kind === "bar_staff") return "bar";
  if (has("Mitglied") || u.kind === "member") return "member";
  return "login";
}
