import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "SWARM",
  description: "Open-source autonomous coding platform",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="min-h-screen bg-[#0d0d1a] text-[#e2e8f0] antialiased">
        {children}
      </body>
    </html>
  );
}
