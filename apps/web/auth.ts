/**
 * Auth.js v5 configuration.
 *
 * STUB STATUS: shipped with placeholder GITHUB_OAUTH_CLIENT_ID /
 * GITHUB_OAUTH_CLIENT_SECRET defaults so the app boots in dev without
 * crashing. Replace with real values from
 * https://github.com/settings/applications/new before deploying.
 * See ROADMAP §"Follow-ups left by stubs" entry A1.3-followup-1.
 *
 * In solo mode (AUTH_SECRET unset on the backend) sign-in is not
 * required — the FastAPI side treats every request as the solo user.
 * Frontend gating against this lives in `useAuthGate()`.
 */

import NextAuth from "next-auth";
import GitHub from "next-auth/providers/github";

export const { handlers, signIn, signOut, auth } = NextAuth({
  // Auth.js v5 requires a secret to initialize even when no provider is
  // actually used. In solo-mode dev we don't sign anyone in, but the
  // SessionProvider still calls /api/auth/session on mount, which would
  // 500 without this. Real prod must override via AUTH_SECRET env.
  secret:
    process.env.AUTH_SECRET ?? "dev-only-stub-secret-do-not-use-in-prod",
  providers: [
    GitHub({
      clientId: process.env.GITHUB_OAUTH_CLIENT_ID ?? "stub-client-id-replace-me",
      clientSecret:
        process.env.GITHUB_OAUTH_CLIENT_SECRET ?? "stub-client-secret-replace-me",
    }),
  ],
  pages: { signIn: "/sign-in" },
  callbacks: {
    async jwt({ token, profile, account }) {
      if (profile && account) {
        // Stable id format the backend uses to key UserRecord rows.
        token.sub = `github:${(profile as unknown as { id: number }).id}`;
        token.github_id = String((profile as unknown as { id: number }).id);
        token.github_login = (profile as { login?: string }).login;
      }
      return token;
    },
    async session({ session, token }) {
      if (session.user) {
        (session.user as { id?: string }).id = token.sub;
        (session.user as { github_id?: string }).github_id = token.github_id as
          | string
          | undefined;
        (session.user as { github_login?: string }).github_login = token.github_login as
          | string
          | undefined;
      }
      return session;
    },
  },
  trustHost: true,
});
