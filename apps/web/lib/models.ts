/**
 * Known model names per provider, for the per-agent model picker.
 * "default" lets the agent use its YAML-configured `model.preferred`.
 *
 * Keep these in sync with what the backend ProviderRegistry actually supports.
 */

export const PROVIDERS = ["anthropic", "openai", "google", "ollama"] as const;
export type Provider = typeof PROVIDERS[number];

export const MODELS_BY_PROVIDER: Record<Provider, string[]> = {
  anthropic: [
    "claude-opus-4-7",
    "claude-sonnet-4-6",
    "claude-haiku-4-5-20251001",
  ],
  openai: [
    "gpt-5",
    "gpt-5-mini",
    "gpt-4o",
    "gpt-4o-mini",
    "o3",
    "o3-mini",
  ],
  google: [
    "gemini-2.5-pro",
    "gemini-2.5-flash",
    "gemini-2.0-flash",
  ],
  ollama: [
    "llama3.1:70b",
    "qwen2.5-coder:32b",
    "deepseek-coder-v2:16b",
  ],
};

export function modelsForProvider(p: string | undefined): string[] {
  if (!p) return [];
  return MODELS_BY_PROVIDER[p as Provider] ?? [];
}
