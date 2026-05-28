/**
 * Mints a short-lived API JWT from the active Auth.js session, then
 * best-effort provisions the user on the backend. The token is what
 * the React client sends to FastAPI as `Authorization: Bearer …`.
 *
 * STUB STATUS:
 * - No rate limiting (see ROADMAP A1.3-followup-3).
 * - Provisioning failure is swallowed (logged-and-ignored), which means
 *   first-sign-in users may briefly see 403s on /me until the next
 *   token refresh — fine for dev, must be hardened for prod.
 */

import { auth } from "@/auth";
import { SignJWT } from "jose";
import { NextResponse } from "next/server";

const TOKEN_TTL_SECONDS = 60 * 60;
const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export async function GET() {
  const session = await auth();
  if (!session?.user) {
    return NextResponse.json({ error: "unauthenticated" }, { status: 401 });
  }
  const secret = process.env.AUTH_SECRET;
  if (!secret) {
    return NextResponse.json(
      { error: "AUTH_SECRET not configured on the Next.js process" },
      { status: 500 },
    );
  }

  const user = session.user as {
    id?: string;
    github_id?: string;
    github_login?: string;
    name?: string | null;
    email?: string | null;
    image?: string | null;
  };

  const token = await new SignJWT({
    github_id: user.github_id,
    github_login: user.github_login,
    name: user.name ?? undefined,
    email: user.email ?? undefined,
  })
    .setSubject(user.id ?? "")
    .setProtectedHeader({ alg: "HS256" })
    .setIssuedAt()
    .setExpirationTime(`${TOKEN_TTL_SECONDS}s`)
    .setAudience("swarm-api")
    .sign(new TextEncoder().encode(secret));

  // Best-effort: ask the API to provision the user/org/workspace if
  // they don't already exist. Failure here is non-fatal — the client
  // can retry, and the API is idempotent.
  try {
    await fetch(`${API_URL}/auth/provision-user`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify({
        github_id: user.github_id,
        github_login: user.github_login,
        name: user.name,
        email: user.email,
        avatar_url: user.image,
      }),
    });
  } catch (err) {
    // Intentional: provisioning is best-effort here. Tracked in ROADMAP
    // A1.3-followup-4. The client will see a 403 from /me until the
    // backend provision call succeeds.
    console.warn("[swarm-token] provision-user failed:", err);
  }

  return NextResponse.json({ token, expires_in: TOKEN_TTL_SECONDS });
}
