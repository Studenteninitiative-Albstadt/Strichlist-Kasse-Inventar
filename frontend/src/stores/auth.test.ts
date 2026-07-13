import { beforeEach, describe, expect, it, vi } from "vitest";
import { createPinia, setActivePinia } from "pinia";

import { homeRouteNameForUser, useAuthStore } from "@/stores/auth";

const me = {
  id: 1,
  username: "moritz",
  display_name: "Moritz",
  kind: "member",
  is_superuser: false,
  role_names: ["Mitglied"],
};

vi.mock("@/api/auth", async (importOriginal) => {
  const mod = await importOriginal<typeof import("@/api/auth")>();
  return {
    ...mod,
    authApi: {
      me: vi.fn(),
      login: vi.fn(),
      logout: vi.fn().mockResolvedValue({}),
      devices: vi.fn(),
      revokeDevice: vi.fn(),
    },
  };
});

import { authApi } from "@/api/auth";

describe("auth store login", () => {
  beforeEach(() => {
    setActivePinia(createPinia());
    vi.clearAllMocks();
  });

  it("sets the user on a normal login", async () => {
    vi.mocked(authApi.login).mockResolvedValue({ data: me } as never);
    const store = useAuthStore();
    const result = await store.login("moritz", "pw");
    expect(result).toBe("ok");
    expect(store.user?.username).toBe("moritz");
    expect(store.hasRole("Mitglied")).toBe(true);
    expect(store.hasRole("Admin")).toBe(false);
  });

  it("returns totp_required without setting a user", async () => {
    vi.mocked(authApi.login).mockResolvedValue({
      data: { totp_required: true },
    } as never);
    const store = useAuthStore();
    const result = await store.login("moritz", "pw");
    expect(result).toBe("totp_required");
    expect(store.user).toBeNull();
    expect(store.isAuthenticated).toBe(false);
  });

  it("clears the user on logout even if the API call fails", async () => {
    vi.mocked(authApi.login).mockResolvedValue({ data: me } as never);
    vi.mocked(authApi.logout).mockRejectedValue(new Error("network"));
    const store = useAuthStore();
    await store.login("moritz", "pw");
    await store.logout().catch(() => undefined);
    expect(store.user).toBeNull();
  });
});

describe("homeRouteNameForUser", () => {
  it("routes by role priority admin > bar > member", () => {
    const base = { isSuperuser: false };
    expect(homeRouteNameForUser({ ...base, roles: ["Admin", "Mitglied"] })).toBe("admin");
    expect(homeRouteNameForUser({ ...base, roles: ["Bar"] })).toBe("bar");
    expect(homeRouteNameForUser({ ...base, roles: ["Mitglied"] })).toBe("member");
    expect(homeRouteNameForUser({ ...base, roles: [] })).toBe("login");
    expect(homeRouteNameForUser(null)).toBe("login");
  });

  it("falls back to the account kind when no group is set", () => {
    expect(
      homeRouteNameForUser({ roles: [], isSuperuser: false, kind: "bar_staff" }),
    ).toBe("bar");
  });

  it("superusers land in the admin area", () => {
    expect(homeRouteNameForUser({ roles: [], isSuperuser: true })).toBe("admin");
  });
});
