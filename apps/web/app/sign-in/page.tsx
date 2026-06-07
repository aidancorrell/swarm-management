import Link from "next/link";
import { signIn } from "@/auth";
import { Button, Card } from "@/components/ui";

export default function SignInPage() {
  return (
    <main className="ds-aurora flex min-h-screen items-center justify-center px-6">
      <div className="w-full max-w-sm">
        <Link
          href="/"
          className="mb-8 flex items-center justify-center gap-2.5"
        >
          <span className="grid h-8 w-8 place-items-center rounded-ds-sm bg-[var(--ds-accent)] text-sm font-bold text-[var(--ds-accent-text)]">
            s
          </span>
          <span className="text-[var(--ds-text-lg)] font-semibold tracking-[-0.02em]">
            swarm
          </span>
        </Link>

        <Card tone="elevated" pad="lg">
          <h1 className="mb-1.5 text-[var(--ds-text-lg)] font-semibold tracking-[-0.02em]">
            Sign in to swarm
          </h1>
          <p className="mb-6 text-[var(--ds-text-sm)] text-[var(--ds-text-secondary)]">
            Authenticate with GitHub to access your workspace.
          </p>

          <form
            action={async () => {
              "use server";
              await signIn("github", { redirectTo: "/app" });
            }}
          >
            <Button type="submit" size="lg" className="w-full">
              <GithubGlyph /> Continue with GitHub
            </Button>
          </form>

          <p className="mt-6 text-[var(--ds-text-xs)] leading-relaxed text-[var(--ds-text-tertiary)]">
            New here? An account and personal workspace are created on first
            sign-in.
          </p>
        </Card>

        <p className="mt-6 text-center text-[var(--ds-text-xs)] text-[var(--ds-text-tertiary)]">
          <Link
            href="/"
            className="hover:text-[var(--ds-text-secondary)] transition-colors"
          >
            ← Back to home
          </Link>
        </p>
      </div>
    </main>
  );
}

function GithubGlyph() {
  return (
    <svg
      width="16"
      height="16"
      viewBox="0 0 24 24"
      fill="currentColor"
      aria-hidden
    >
      <path d="M12 0C5.37 0 0 5.37 0 12c0 5.3 3.44 9.8 8.21 11.39.6.11.79-.26.79-.58v-2c-3.34.73-4.04-1.61-4.04-1.61-.55-1.39-1.34-1.76-1.34-1.76-1.1-.75.08-.74.08-.74 1.22.09 1.86 1.25 1.86 1.25 1.08 1.85 2.83 1.31 3.52 1 .11-.78.42-1.31.76-1.61-2.66-.3-5.47-1.33-5.47-5.93 0-1.31.47-2.38 1.24-3.22-.13-.3-.54-1.52.12-3.17 0 0 1.01-.32 3.3 1.23a11.5 11.5 0 0 1 6 0c2.29-1.55 3.3-1.23 3.3-1.23.66 1.65.25 2.87.12 3.17.77.84 1.24 1.91 1.24 3.22 0 4.61-2.81 5.63-5.49 5.92.43.37.81 1.1.81 2.22v3.29c0 .32.19.7.8.58A12 12 0 0 0 24 12c0-6.63-5.37-12-12-12Z" />
    </svg>
  );
}
