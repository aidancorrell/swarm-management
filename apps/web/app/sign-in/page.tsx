import { signIn } from "@/auth";

export default function SignInPage() {
  return (
    <main className="min-h-screen flex items-center justify-center">
      <div className="max-w-md w-full px-6 py-10 border border-[var(--border-color,#444)]">
        <h1 className="text-2xl mb-2">SIGN IN TO SWARM</h1>
        <p className="text-sm opacity-70 mb-6">
          Authenticate with GitHub to access your workspace.
        </p>
        <form
          action={async () => {
            "use server";
            await signIn("github", { redirectTo: "/app" });
          }}
        >
          <button
            type="submit"
            className="w-full px-4 py-3 border border-current hover:bg-[var(--accent,#ffd700)] hover:text-black transition-colors"
          >
            CONTINUE WITH GITHUB →
          </button>
        </form>
        <p className="text-xs opacity-50 mt-6">
          New here? An account + personal workspace are created on first sign-in.
        </p>
      </div>
    </main>
  );
}
