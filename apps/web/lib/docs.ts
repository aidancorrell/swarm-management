/**
 * Doc file loader for the /docs route.
 *
 * Reads markdown out of the repo-root `docs/` directory at build time.
 * The route handlers in app/docs/ import from here so they stay
 * server-only (fs is unavailable in the client bundle).
 */

import fs from "node:fs";
import path from "node:path";

// `apps/web/` → `..` → `..` lands at the repo root.
const REPO_ROOT = path.resolve(process.cwd(), "..", "..");
const DOCS_DIR = path.join(REPO_ROOT, "docs");

export type DocMeta = {
  slug: string;
  title: string;
  /** Short one-sentence summary lifted from the first paragraph. */
  description: string;
};

export type Doc = DocMeta & {
  content: string;
};

/** List all markdown files in `docs/`, sorted for a stable index. */
export function listDocs(): DocMeta[] {
  if (!fs.existsSync(DOCS_DIR)) return [];
  const entries = fs
    .readdirSync(DOCS_DIR, { withFileTypes: true })
    .filter((e) => e.isFile() && e.name.endsWith(".md"))
    .map((e) => e.name.replace(/\.md$/, ""));

  // Stable, hand-curated order so quickstart leads.
  const order = [
    "quickstart",
    "architecture",
    "cli",
    "observability",
    "github-app-setup",
    "contributing-write-an-agent",
    "contributing-add-a-provider",
    "contributing-add-a-tool",
  ];
  entries.sort((a, b) => {
    const ai = order.indexOf(a);
    const bi = order.indexOf(b);
    if (ai === -1 && bi === -1) return a.localeCompare(b);
    if (ai === -1) return 1;
    if (bi === -1) return -1;
    return ai - bi;
  });

  return entries.map((slug) => readDocMeta(slug));
}

export function readDoc(slug: string): Doc | null {
  const file = path.join(DOCS_DIR, `${slug}.md`);
  if (!fs.existsSync(file)) return null;
  const content = fs.readFileSync(file, "utf8");
  const { title, description } = extractMeta(content, slug);
  return { slug, title, description, content };
}

function readDocMeta(slug: string): DocMeta {
  const file = path.join(DOCS_DIR, `${slug}.md`);
  const content = fs.readFileSync(file, "utf8");
  return { slug, ...extractMeta(content, slug) };
}

function extractMeta(
  content: string,
  slug: string,
): { title: string; description: string } {
  const lines = content.split("\n");
  let title = slug;
  let description = "";

  for (const raw of lines) {
    const line = raw.trim();
    if (!title || title === slug) {
      const h1 = line.match(/^#\s+(.+)$/);
      if (h1) {
        title = h1[1].trim();
        continue;
      }
    }
    if (title && title !== slug && !description) {
      if (line.startsWith("#")) continue;
      if (line === "") continue;
      // Strip a leading "> " blockquote marker (we use that for hero
      // pull-quotes in the docs themselves).
      description = line.replace(/^>\s*/, "").trim();
      break;
    }
  }
  // Cap description so the index card doesn't push past the row.
  if (description.length > 180) description = description.slice(0, 177) + "…";
  return { title, description };
}
