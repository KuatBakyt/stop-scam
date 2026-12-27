"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { SearchForm } from "@/components/search-form";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { api } from "@/lib/api";
import type { Category } from "@/lib/types";

export default function HomePage() {
  const [categories, setCategories] = useState<Category[]>([]);

  useEffect(() => {
    api<Category[]>("/categories/").then(setCategories).catch(() => setCategories([]));
  }, []);

  return (
    <div className="space-y-6">
      <section className="space-y-4">
        <h1 className="text-3xl font-semibold tracking-tight">Проверьте сайт перед переводом денег</h1>
        <p className="text-muted-foreground">
          Введите адрес сайта, чтобы увидеть, есть ли о нём опубликованные сообщения пользователей.
        </p>
        <SearchForm />
        <p className="text-sm">
          Не нашли нужное?{" "}
          <Link href="/reports/new" className="underline">
            Сообщить о схеме
          </Link>
        </p>
      </section>

      <Card>
        <CardHeader>
          <CardTitle>Категории схем</CardTitle>
        </CardHeader>
        <CardContent>
          <ul className="grid gap-2 sm:grid-cols-2">
            {categories.map((category) => (
              <li key={category.code} className="rounded-md border bg-background px-3 py-2 text-sm">
                {category.name_ru}
              </li>
            ))}
            {categories.length === 0 && <li className="text-sm text-muted-foreground">Категории пока не добавлены.</li>}
          </ul>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Как пользоваться результатами</CardTitle>
        </CardHeader>
        <CardContent>
          <ul className="list-disc space-y-2 pl-5 text-sm">
            <li>Сообщения пользователей — это сведения от людей, а не установленные факты.</li>
            <li>Отсутствие сообщений не означает, что сайт безопасен.</li>
            <li>Перед переводом денег проверьте реквизиты и сайт самостоятельно.</li>
            <li>Если вы уже перевели деньги, сообщите в банк и в полицию как можно скорее.</li>
          </ul>
        </CardContent>
      </Card>
    </div>
  );
}
