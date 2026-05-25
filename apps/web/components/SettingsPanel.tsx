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
        className="p-2 rounded-md text-slate-400 hover:text-slate-700 hover:bg-slate-100 transition-colors"
        title="Settings"
      >
        ⚙
      </button>
      {open && (
        <div className="absolute right-0 top-10 z-50 w-72 rounded-lg border border-slate-200 bg-white p-4 shadow-lg">
          <h3 className="mb-3 text-sm font-semibold text-slate-800">Settings</h3>
          <label className="block text-xs text-slate-500 mb-1">API Key</label>
          <input
            type="password"
            value={key}
            onChange={(e) => setKey(e.target.value)}
            placeholder="Leave empty if API_KEY not set"
            className="w-full rounded border border-slate-300 px-2 py-1.5 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
          />
          <button
            onClick={save}
            className="mt-3 w-full rounded bg-blue-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-blue-700"
          >
            Save
          </button>
        </div>
      )}
    </div>
  );
}
