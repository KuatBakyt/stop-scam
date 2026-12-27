import Link from "next/link";

export function SiteFooter() {
  return (
    <footer className="mt-auto border-t">
      <div className="mx-auto max-w-5xl space-y-2 px-4 py-6 text-sm text-muted-foreground">
        <p>Сообщения пользователей не являются установленным фактом. Платформа не заменяет полицию и суд.</p>
        <p className="flex flex-wrap gap-3">
          <Link href="/rules" className="hover:underline">
            Правила
          </Link>
          <Link href="/privacy" className="hover:underline">
            Конфиденциальность
          </Link>
          <Link href="/terms" className="hover:underline">
            Соглашение
          </Link>
        </p>
      </div>
    </footer>
  );
}
