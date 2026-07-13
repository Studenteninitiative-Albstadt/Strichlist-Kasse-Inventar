<script setup lang="ts">
import logoFullBlack from "@/assets/logos/SIA_logo_black.svg";
import logoFullWhite from "@/assets/logos/SIA_logo.svg";
import logoMarkBlack from "@/assets/logos/Sia_klein_black.svg";
import logoMarkWhite from "@/assets/logos/Sia_klein_Schwarz_Transp.svg";

/**
 * SIA logo, context-aware:
 *  - variant: full word-mark (login) vs. small mark (navbar)
 *  - tone: "light" = white logo for dark surfaces (default: both current
 *    surfaces are dark), "dark" = black logo for light surfaces (print,
 *    documents, future light contexts).
 */
const props = withDefaults(
  defineProps<{ variant?: "login" | "navbar"; tone?: "light" | "dark" }>(),
  { variant: "navbar", tone: "light" },
);

const src = () => {
  if (props.variant === "login") {
    return props.tone === "dark" ? logoFullBlack : logoFullWhite;
  }
  return props.tone === "dark" ? logoMarkBlack : logoMarkWhite;
};
</script>

<template>
  <img
    :src="src()"
    :class="props.variant === 'login' ? 'sia-logo--login' : 'sia-logo--navbar'"
    alt="SIA"
  />
</template>
