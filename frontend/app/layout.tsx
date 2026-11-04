import type { Metadata } from "next";

import "./globals.css";

export const metadata: Metadata = {
  title: "AgentShield-X | Workspace",
  description: "Local development foundation for AgentShield-X runtime security.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en" className="dark">
      <body>{children}</body>
    </html>
  );
}
