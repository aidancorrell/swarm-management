"use client";
import { useState, useEffect } from "react";
import { THEMES, applyTheme, getSavedTheme, type ThemeId } from "@/lib/theme";

export function SettingsPanel() {
  const [open, setOpen] = useState(false);
  const [key, setKey] = useState("");
  const [theme, setTheme] = useState<ThemeId>(getSavedTheme);

  useEffect(() => {
    setKey(localStorage.getItem("swarm_api_key") ?? "");
  }, []);

  function save() {
    localStorage.setItem("swarm_api_key", key);
    setOpen(false);
  }

  function handleThemeChange(id: ThemeId) {
    setTheme(id);
    applyTheme(id);
  }

  return (
    <div className="relative">
      <button
        onClick={() => setOpen((v) => !v)}
        className="p-2 rounded-md transition-colors"
        style={{
          color: "var(--text-dim)",
          fontFamily: "var(--font-body)",
        }}
        title="Settings"
      >
        ⚙
      </button>
      {open && (
        <div
          className="absolute right-0 top-10 z-50 w-80 shadow-lg"
          style={{
            background: "var(--bg-panel)",
            border: "1px solid var(--border-hi)",
            borderRadius: "var(--panel-radius)",
            padding: "16px",
          }}
        >
          <h3
            className="mb-4 text-sm font-semibold"
            style={{ color: "var(--text-main)", fontFamily: "var(--font-heading)" }}
          >
            Settings
          </h3>

          {/* Theme switcher */}
          <div className="mb-4">
            <label
              className="block text-xs mb-2"
              style={{ color: "var(--text-dim)", fontFamily: "var(--font-body)" }}
            >
              Theme
            </label>
            <div
              style={{
                display: "grid",
                gridTemplateColumns: "repeat(4, 1fr)",
                gap: "6px",
              }}
            >
              {THEMES.map((t) => (
                <button
                  key={t.id}
                  onClick={() => handleThemeChange(t.id)}
                  title={t.name}
                  style={{
                    fontFamily: "var(--font-body)",
                    fontSize: "11px",
                    padding: "6px 4px",
                    display: "flex",
                    flexDirection: "column",
                    alignItems: "center",
                    gap: "3px",
                    background:
                      theme === t.id
                        ? "color-mix(in srgb, var(--gold) 15%, transparent)"
                        : "var(--bg-card)",
                    border: `1px solid ${theme === t.id ? "var(--gold)" : "var(--border-hi)"}`,
                    borderRadius: "var(--panel-radius)",
                    color: theme === t.id ? "var(--text-gold)" : "var(--text-dim)",
                    cursor: "pointer",
                    transition: "all 0.15s",
                    lineHeight: 1,
                  }}
                >
                  <span style={{ fontSize: "16px", lineHeight: 1 }}>{t.icon}</span>
                  <span style={{ fontSize: "9px", textAlign: "center", textTransform: "uppercase", letterSpacing: "0.03em" }}>
                    {t.name}
                  </span>
                </button>
              ))}
            </div>
          </div>

          {/* API Key */}
          <div>
            <label
              className="block text-xs mb-1"
              style={{ color: "var(--text-dim)", fontFamily: "var(--font-body)" }}
            >
              API Key
            </label>
            <input
              type="password"
              value={key}
              onChange={(e) => setKey(e.target.value)}
              placeholder="Leave empty if API_KEY not set"
              className="input-pixel"
              style={{ fontFamily: "var(--font-mono)", fontSize: "12px" }}
            />
            <button
              onClick={save}
              className="btn-pixel mt-3 w-full"
            >
              Save
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
