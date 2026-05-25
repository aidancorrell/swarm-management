"use client";
import { useState, useEffect } from "react";

export function SettingsPanel() {
  const [open, setOpen] = useState(false);
  const [key, setKey] = useState("");

  useEffect(() => {
    setKey(localStorage.getItem("swarm_api_key") ?? "");
  }, []);

  function save() {
    localStorage.setItem("swarm_api_key", key);
    setOpen(false);
  }

  return (
    <div className="relative">
      <button
        onClick={() => setOpen((v) => !v)}
        style={{
          fontFamily: "'Press Start 2P', monospace",
          fontSize: 12,
          padding: "6px 8px",
          background: "transparent",
          border: "1px solid #1a2a4a",
          color: "#4a6fa5",
          cursor: "pointer",
          transition: "color 0.15s, border-color 0.15s",
        }}
        onMouseEnter={(e) => {
          (e.target as HTMLButtonElement).style.color = "#ffd700";
          (e.target as HTMLButtonElement).style.borderColor = "#ffd700";
        }}
        onMouseLeave={(e) => {
          (e.target as HTMLButtonElement).style.color = "#4a6fa5";
          (e.target as HTMLButtonElement).style.borderColor = "#1a2a4a";
        }}
        title="Settings"
      >
        ⚙
      </button>
      {open && (
        <div
          className="absolute right-0 top-10 z-50 pixel-box"
          style={{ width: 280, zIndex: 100 }}
        >
          <div className="pixel-titlebar">SETTINGS</div>
          <div className="p-4 space-y-3">
            <div>
              <div style={{ fontSize: 7, color: "#94a3b8", marginBottom: 6, letterSpacing: "0.08em" }}>
                API KEY
              </div>
              <input
                type="password"
                value={key}
                onChange={(e) => setKey(e.target.value)}
                placeholder="Leave empty if API_KEY not set"
                className="input-pixel"
                style={{ fontSize: 12, fontFamily: "'VT323', monospace", padding: "6px 10px" }}
              />
            </div>
            <button
              onClick={save}
              className="btn-pixel btn-pixel-green w-full"
              style={{ width: "100%" }}
            >
              ▶ SAVE
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
