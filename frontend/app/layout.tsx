import type { Metadata } from "next";
import { DashboardShell } from "@/components/dashboard-shell";
import { OperatorProvider } from "@/components/operator-context";

import "./globals.css";

export const metadata: Metadata = {
  title: "AgentShield-X | Security workspace",
  description: "Investigate actual agent activity, security decisions and source evidence.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en" className="dark">
      <body>
        <OperatorProvider>
          <DashboardShell>{children}</DashboardShell>
        </OperatorProvider>
      </body>
    </html>
  );
}
