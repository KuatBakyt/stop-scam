import type { Metadata } from "next";
import type { ReactNode } from "react";

import "./globals.css";
import { SiteFooter } from "@/components/site-footer";
import { SiteHeader } from "@/components/site-header";
import { AuthProvider } from "@/lib/auth-context";

export const metadata: Metadata = {
  title: "Stop Scam",
  description: "Проверка подозрительных сайтов и сообщения о мошеннических схемах.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="ru">
      <body className="flex min-h-screen flex-col bg-muted/30 text-foreground antialiased">
        <AuthProvider>
          <SiteHeader />
          <main className="mx-auto w-full max-w-3xl flex-1 px-4 py-8">{children}</main>
          <SiteFooter />
        </AuthProvider>
      </body>
    </html>
  );
}
