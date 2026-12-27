"use client";

import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

export function SearchForm({ initialValue = "" }: { initialValue?: string }) {
  const router = useRouter();
  const [value, setValue] = useState(initialValue);

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    const query = value.trim();
    if (query.length < 3) return;
    router.push(`/search?q=${encodeURIComponent(query)}`);
  }

  return (
    <form onSubmit={handleSubmit} className="flex flex-col gap-3 sm:flex-row" role="search">
      <Input
        name="q"
        value={value}
        onChange={(event) => setValue(event.target.value)}
        placeholder="Например: example.kz"
        minLength={3}
        maxLength={255}
        required
        autoComplete="off"
        autoCapitalize="off"
        spellCheck={false}
        aria-label="Адрес сайта"
      />
      <Button type="submit" className="sm:w-auto">
        Проверить
      </Button>
    </form>
  );
}
