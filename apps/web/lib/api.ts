/**
 * Tiny API client.
 *
 * Phase 0 surface area:
 *   - streamComplete(prompt) — POST /complete, yields text chunks
 *
 * Once the architect agent lands (deliverable 7), this will gain
 * `streamAgentRun(agentId, prompt)` against `/agents/{id}/run`.
 */

export const API_URL =
  (typeof process !== "undefined" && process.env.NEXT_PUBLIC_API_URL) ||
  "http://localhost:8000";

export async function* streamComplete(
  prompt: string,
  options: { model?: string; signal?: AbortSignal } = {},
): AsyncGenerator<string, void, void> {
  const res = await fetch(`${API_URL}/complete`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ prompt, model: options.model ?? "claude-opus-4-7" }),
    signal: options.signal,
  });

  if (!res.ok || !res.body) {
    const detail = await res.text().catch(() => "");
    throw new Error(`API ${res.status}: ${detail || res.statusText}`);
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      yield decoder.decode(value, { stream: true });
    }
    const tail = decoder.decode();
    if (tail) yield tail;
  } finally {
    reader.releaseLock();
  }
}
