import { beforeEach, describe, expect, it, vi } from "vitest";

import api from "@/api/client";

/**
 * The axios instance carries two contracts:
 *  1. unsafe methods echo the csrftoken cookie as X-CSRFToken
 *  2. a 401 outside /auth/ redirects to /login (session expired mid-use)
 */

function runRequestInterceptor(config: Record<string, unknown>) {
  const handler = (
    api.interceptors.request as unknown as {
      handlers: { fulfilled: (c: unknown) => unknown }[];
    }
  ).handlers[0];
  return handler.fulfilled(config) as {
    headers: Map<string, string> & { set: (k: string, v: string) => void; get: (k: string) => string | undefined };
  };
}

function runResponseErrorInterceptor(error: unknown) {
  const handler = (
    api.interceptors.response as unknown as {
      handlers: { rejected: (e: unknown) => Promise<unknown> }[];
    }
  ).handlers[0];
  return handler.rejected(error);
}

describe("csrf request interceptor", () => {
  beforeEach(() => {
    document.cookie = "csrftoken=test-token";
  });

  it("adds X-CSRFToken on POST", () => {
    const headers = new Headers() as unknown as { set: (k: string, v: string) => void; get: (k: string) => string | null; delete: (k: string) => void };
    const cfg = runRequestInterceptor({ method: "post", headers });
    expect(cfg.headers.get("X-CSRFToken")).toBe("test-token");
  });

  it("does not add X-CSRFToken on GET", () => {
    const headers = new Headers() as unknown as { set: (k: string, v: string) => void; get: (k: string) => string | null; delete: (k: string) => void };
    const cfg = runRequestInterceptor({ method: "get", headers });
    expect(cfg.headers.get("X-CSRFToken")).toBeNull();
  });
});

describe("401 response interceptor", () => {
  it("redirects to /login on 401 outside /auth/", async () => {
    const assign = vi.fn();
    vi.stubGlobal("location", { pathname: "/member", assign });
    Object.defineProperty(window, "location", {
      value: { pathname: "/member", assign },
      writable: true,
    });

    await expect(
      runResponseErrorInterceptor({
        response: { status: 401 },
        config: { url: "/members/me/tally/" },
      }),
    ).rejects.toBeTruthy();
    expect(assign).toHaveBeenCalledWith("/login");
  });

  it("does NOT redirect for /auth/ endpoints (login errors stay in the form)", async () => {
    const assign = vi.fn();
    Object.defineProperty(window, "location", {
      value: { pathname: "/login", assign },
      writable: true,
    });

    await expect(
      runResponseErrorInterceptor({
        response: { status: 401 },
        config: { url: "/auth/me/" },
      }),
    ).rejects.toBeTruthy();
    expect(assign).not.toHaveBeenCalled();
  });
});
