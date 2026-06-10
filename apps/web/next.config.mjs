import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));

/** @type {import('next').NextConfig} */
const nextConfig = {
  output: "standalone",
  // Pin the monorepo root so the standalone bundle always lands at
  // .next/standalone/apps/web/server.js — Next otherwise infers the
  // root from lockfile location, and the Docker CMD path depends on it.
  // (Top-level outputFileTracingRoot is Next 15+; 14.x wants it here.)
  experimental: {
    outputFileTracingRoot: path.join(__dirname, "../.."),
  },
  reactStrictMode: true,
};

export default nextConfig;
