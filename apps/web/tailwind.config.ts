import type { Config } from "tailwindcss";
import typography from "@tailwindcss/typography";

const config: Config = {
  content: [
    "./app/**/*.{ts,tsx}",
    "./components/**/*.{ts,tsx}",
    "./lib/**/*.{ts,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        background:   "#0d0d1a",
        foreground:   "#e2e8f0",
        muted:        "#16213e",
        accent:       "#4fc3f7",
        "bg-panel":   "#1a1a2e",
        "bg-window":  "#16213e",
        "bg-card":    "#0f3460",
        "px-gold":    "#ffd700",
        "px-blue":    "#4fc3f7",
        "px-red":     "#ef5350",
        "px-green":   "#66bb6a",
        "px-amber":   "#ffb300",

        // --- Design-system semantic tokens (resolve inside .ds-root) ---
        // Reference the CSS vars so primitives read cleanly, e.g.
        // `bg-ds-surface-2 text-ds border-ds`.
        ds: {
          bg:        "var(--ds-bg)",
          surface:   "var(--ds-surface-1)",
          "surface-2": "var(--ds-surface-2)",
          "surface-3": "var(--ds-surface-3)",
          "surface-4": "var(--ds-surface-4)",
          border:    "var(--ds-border)",
          "border-subtle": "var(--ds-border-subtle)",
          "border-strong": "var(--ds-border-strong)",
          text:      "var(--ds-text)",
          secondary: "var(--ds-text-secondary)",
          tertiary:  "var(--ds-text-tertiary)",
          accent:    "var(--ds-accent)",
          "accent-hover": "var(--ds-accent-hover)",
          success:   "var(--ds-success)",
          warning:   "var(--ds-warning)",
          danger:    "var(--ds-danger)",
          info:      "var(--ds-info)",
        },
      },
      fontFamily: {
        pixel: ['"Press Start 2P"', "monospace"],
        vt:    ['"VT323"', "monospace"],
        sans:  ["var(--ds-font-sans)", "system-ui", "sans-serif"],
        mono:  ["var(--ds-font-mono)", "ui-monospace", "monospace"],
      },
      borderRadius: {
        ds:      "var(--ds-radius)",
        "ds-sm": "var(--ds-radius-sm)",
        "ds-lg": "var(--ds-radius-lg)",
        "ds-xl": "var(--ds-radius-xl)",
      },
      boxShadow: {
        pixel:  "4px 4px 0 #070b14",
        "pixel-sm": "2px 2px 0 #070b14",
        ds:      "var(--ds-shadow)",
        "ds-sm": "var(--ds-shadow-sm)",
        "ds-lg": "var(--ds-shadow-lg)",
      },
    },
  },
  plugins: [typography],
};

export default config;
