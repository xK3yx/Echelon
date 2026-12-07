import type { Config } from "tailwindcss";
import { TOKENS } from "./src/lib/tokens";

const config: Config = {
  content: [
    "./src/pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        // The night palette (single source: src/lib/tokens.ts).
        ground: TOKENS.ground,
        panel: TOKENS.panel,
        rule: TOKENS.rule,
        ringline: TOKENS.ringline,
        edge: TOKENS.edge,
        ink: { DEFAULT: TOKENS.ink, 2: TOKENS.ink2 },
        coral: TOKENS.coral,

        // Legacy semantic names, remapped onto the night palette so surfaces
        // not yet rebuilt (Tasks 7-10) stay legible. New code uses the names above.
        border: TOKENS.rule,
        input: TOKENS.edge,
        ring: TOKENS.white,
        background: TOKENS.ground,
        foreground: TOKENS.ink,
        primary: { DEFAULT: TOKENS.white, foreground: TOKENS.ground },
        secondary: { DEFAULT: TOKENS.panel, foreground: TOKENS.ink },
        destructive: { DEFAULT: TOKENS.ink, foreground: TOKENS.ground },
        muted: { DEFAULT: TOKENS.panel, foreground: TOKENS.ink2 },
        accent: { DEFAULT: TOKENS.panel, foreground: TOKENS.white },
        card: { DEFAULT: TOKENS.panel, foreground: TOKENS.ink },
      },
      fontFamily: {
        serif: ["var(--font-serif)", "Georgia", "serif"],
        sans: ["var(--font-sans)", "system-ui", "sans-serif"],
      },
      // Rectangular world: nothing rounder than 2px except full circles.
      borderRadius: {
        sm: "2px",
        md: "2px",
        lg: "2px",
        xl: "2px",
        "2xl": "2px",
      },
    },
  },
  plugins: [],
};

export default config;
