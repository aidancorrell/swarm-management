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
      },
      fontFamily: {
        pixel: ['"Press Start 2P"', "monospace"],
        vt:    ['"VT323"', "monospace"],
      },
      boxShadow: {
        pixel:  "4px 4px 0 #070b14",
        "pixel-sm": "2px 2px 0 #070b14",
      },
    },
  },
  plugins: [typography],
};

export default config;
