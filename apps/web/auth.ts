/**
 * Auth.js v5 configuration.
 *
 * In solo mode (AUTH_SECRET unset on the backend) sign-in is not
 * required — the FastAPI side treats every request as the solo user,
 * and the stub OAuth defaults below let the app boot without crashing.
 * Frontend gating against this lives in `useAuthGate()`.
 *
 * If AUTH_SECRET *is* set (multi-tenant mode) but the OAuth client
 * credentials are still the stubs, we throw at module load instead of
 * silently returning "Invalid client" from GitHub on every callback.
 * Caught early by Next at build/start; deliberate, see ROADMAP P1.2.
 */

import NextAuth from "next-auth";
import GitHub from "next-auth/providers/github";

const STUB_OAUTH_CLIENT_ID = "stub-client-id-replace-me";
const STUB_OAUTH_CLIENT_SECRET = "stub-client-secret-replace-me";
const STUB_AUTH_SECRET = "dev-only-stub-secret-do-not-use-in-prod";

const authSecret = process.env.AUTH_SECRET ?? STUB_AUTH_SECRET;
const oauthClientId = process.env.GITHUB_OAUTH_CLIENT_ID ?? STUB_OAUTH_CLIENT_ID;
const oauthClientSecret =
  process.env.GITHUB_OAUTH_CLIENT_SECRET ?? STUB_OAUTH_CLIENT_SECRET;

// Multi-tenant mode is signalled by AUTH_SECRET being set to something
// other than the stub. In that mode the app actually attempts a GitHub
// OAuth dance; leaving the stub OAuth credentials in place would land
// every sign-in on GitHub's "Invalid client" error page with no useful
// logs. Fail loud at boot instead.
const inMultiTenantMode =
  !!process.env.AUTH_SECRET && authSecret !== STUB_AUTH_SECRET;
if (inMultiTenantMode) {
  if (oauthClientId === STUB_OAUTH_CLIENT_ID) {
    throw new Error(
      "AUTH_SECRET is set but GITHUB_OAUTH_CLIENT_ID is still the stub " +
        "value. Register a GitHub OAuth App at " +
        "https://github.com/settings/applications/new and set " +
        "GITHUB_OAUTH_CLIENT_ID / GITHUB_OAUTH_CLIENT_SECRET. " +
        "See ROADMAP §Block 3.",
    );
  }
  if (oauthClientSecret === STUB_OAUTH_CLIENT_SECRET) {
    throw new Error(
      "AUTH_SECRET is set but GITHUB_OAUTH_CLIENT_SECRET is still the " +
        "stub value. See ROADMAP §Block 3.",
    );
  }
}

export const { handlers, signIn, signOut, auth } = NextAuth({
  // Auth.js v5 requires a secret to initialize even when no provider is
  // actually used. In solo-mode dev we don't sign anyone in, but the
  // SessionProvider still calls /api/auth/session on mount, which would
  // 500 without this. Real prod must override via AUTH_SECRET env.
  secret: authSecret,
  providers: [
    GitHub({
      clientId: oauthClientId,
      clientSecret: oauthClientSecret,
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
