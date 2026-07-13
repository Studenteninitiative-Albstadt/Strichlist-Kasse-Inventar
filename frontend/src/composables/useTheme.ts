import { ref } from "vue";

/**
 * Light/dark theme via Bootstrap 5.3's `data-bs-theme` attribute.
 *
 * - First visit follows the OS preference (prefers-color-scheme).
 * - An explicit choice is persisted in localStorage and wins from then on.
 * - Brand surfaces (login, kiosk, splash, navbar) stay black in BOTH themes —
 *   they are part of the corporate identity, not of the color scheme.
 */

export type Theme = "light" | "dark";

const STORAGE_KEY = "sia-theme";

function systemTheme(): Theme {
  return window.matchMedia?.("(prefers-color-scheme: dark)").matches
    ? "dark"
    : "light";
}

function storedTheme(): Theme | null {
  try {
    const v = localStorage.getItem(STORAGE_KEY);
    return v === "light" || v === "dark" ? v : null;
  } catch {
    return null;
  }
}

const theme = ref<Theme>("light");

function apply(t: Theme) {
  theme.value = t;
  document.documentElement.setAttribute("data-bs-theme", t);
}

/** Called once at app bootstrap (before mount, so there is no light flash). */
export function initTheme() {
  apply(storedTheme() ?? systemTheme());
  // Follow OS changes as long as the user hasn't chosen explicitly.
  window
    .matchMedia?.("(prefers-color-scheme: dark)")
    ?.addEventListener?.("change", (e) => {
      if (storedTheme() === null) apply(e.matches ? "dark" : "light");
    });
}

export function useTheme() {
  function setTheme(t: Theme) {
    apply(t);
    try {
      localStorage.setItem(STORAGE_KEY, t);
    } catch {
      /* private mode etc. — theme just won't persist */
    }
  }
  function toggleTheme() {
    setTheme(theme.value === "dark" ? "light" : "dark");
  }
  return { theme, setTheme, toggleTheme };
}
