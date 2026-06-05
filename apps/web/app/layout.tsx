import type { Metadata } from "next";
import { SessionProviderWrapper } from "@/components/SessionProviderWrapper";
import { ToastProvider } from "@/components/Toast";
import "./globals.css";
import "./design-system.css";

export const metadata: Metadata = {
  title: "swarm",
  description: "Open-source autonomous coding platform",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="min-h-screen antialiased">
        {/* Anti-FOUC: apply saved theme before first paint */}
        <script
          dangerouslySetInnerHTML={{
            __html: `(function(){var t=localStorage.getItem('swarm_theme')||'studio';document.documentElement.dataset.theme=t;})();`,
          }}
        />
        <a href="#main-content" className="skip-link">
          Skip to main content
        </a>
        <SessionProviderWrapper>
          <ToastProvider>{children}</ToastProvider>
        </SessionProviderWrapper>
      </body>
    </html>
  );
}
