"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";

import { Button } from "@/components/ui/button";
import { useAuth } from "@/lib/auth-context";

export function SiteHeader() {
  const { user, loading, logout } = useAuth();
  const router = useRouter();

  async function handleLogout() {
    await logout();
    router.push("/");
  }

  return (
    <header className="border-b bg-background">
      <div className="mx-auto flex max-w-5xl flex-wrap items-center justify-between gap-3 px-4 py-3">
        <Link href="/" className="text-lg font-semibold tracking-tight">
          Stop Scam
        </Link>

        <nav className="flex flex-wrap items-center gap-4 text-sm">
          <Link href="/search" className="hover:underline">
            Проверить
          </Link>
          {!loading && user && (
            <>
              <Link href="/reports/new" className="hover:underline">
                Сообщить
              </Link>
              <Link href="/reports/mine" className="hover:underline">
                Мои сообщения
              </Link>
              {user.is_moderator && (
                <Link href="/moderation" className="hover:underline">
                  Модерация
                </Link>
              )}
              <span className="text-muted-foreground">{user.email}</span>
              <Button variant="outline" size="sm" onClick={handleLogout}>
                Выйти
              </Button>
            </>
          )}
          {!loading && !user && (
            <>
              <Link href="/login" className="hover:underline">
                Войти
              </Link>
              <Link href="/register" className="hover:underline">
                Регистрация
              </Link>
            </>
          )}
        </nav>
      </div>
    </header>
  );
}
