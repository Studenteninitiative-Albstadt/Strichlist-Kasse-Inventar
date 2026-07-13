import { beforeEach, describe, expect, it } from "vitest";

import { initTheme, useTheme } from "@/composables/useTheme";

describe("useTheme", () => {
  beforeEach(() => {
    localStorage.clear();
    document.documentElement.removeAttribute("data-bs-theme");
  });

  it("applies a theme on init (system default)", () => {
    initTheme();
    const attr = document.documentElement.getAttribute("data-bs-theme");
    expect(["light", "dark"]).toContain(attr);
  });

  it("toggle switches the attribute and persists the choice", () => {
    initTheme();
    const { theme, toggleTheme } = useTheme();
    const before = theme.value;
    toggleTheme();
    const after = before === "dark" ? "light" : "dark";
    expect(theme.value).toBe(after);
    expect(document.documentElement.getAttribute("data-bs-theme")).toBe(after);
    expect(localStorage.getItem("sia-theme")).toBe(after);
  });

  it("a stored choice wins over the system preference on init", () => {
    localStorage.setItem("sia-theme", "dark");
    initTheme();
    expect(document.documentElement.getAttribute("data-bs-theme")).toBe("dark");
  });
});
