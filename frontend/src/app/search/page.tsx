"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";

import { SearchForm } from "@/components/search-form";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { api, errorMessage } from "@/lib/api";
import type { SearchResult } from "@/lib/types";

function SearchResults() {
  const params = useSearchParams();
  const query = params.get("q")?.trim() ?? "";
  const [response, setResponse] = useState<{ query: string; data?: SearchResult; error?: string } | null>(null);

  useEffect(() => {
    if (query.length < 3) return;
    let active = true;
    api<SearchResult>(`/search/?q=${encodeURIComponent(query)}`)
      .then((data) => active && setResponse({ query, data }))
      .catch((err) => active && setResponse({ query, error: errorMessage(err) }));
    return () => {
      active = false;
    };
  }, [query]);

  const current = response?.query === query ? response : null;
  const loading = query.length >= 3 && current === null;
  const error = current?.error ?? null;
  const data = current?.data ?? null;
  const domain = data?.query.normalized;
  const result = data?.result;

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold tracking-tight">Проверка адреса</h1>
      <SearchForm initialValue={query} />

      {loading && <p className="text-sm text-muted-foreground">Проверяем…</p>}
      {error && (
        <Alert variant="destructive">
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      )}

      {result?.status === "unsupported" && (
        <Alert>
          <AlertDescription>{result.message}</AlertDescription>
        </Alert>
      )}

      {result && domain && (result.status === "found" || result.status === "not_found") && (
        <Card>
          <CardHeader>
            <CardTitle>{domain}</CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            {result.status === "found" ? (
              <>
                <p className="text-lg">
                  Опубликовано сообщений: <strong>{result.published_count}</strong>
                </p>
                {result.last_published_at && (
                  <p className="text-sm text-muted-foreground">
                    Последнее сообщение: {new Date(result.last_published_at).toLocaleString("ru-RU")}
                  </p>
                )}
                <ul className="flex flex-wrap gap-2">
                  {result.categories?.map((item) => (
                    <li key={item.code}>
                      <Badge variant="secondary">
                        {item.name} — {item.count}
                      </Badge>
                    </li>
                  ))}
                </ul>
              </>
            ) : (
              <p>Опубликованных сообщений не найдено.</p>
            )}
            <Alert>
              <AlertDescription>{result.disclaimer}</AlertDescription>
            </Alert>
            <p className="text-sm">
              Видели мошенничество с этим сайтом?{" "}
              <Link href={`/reports/new?identifier=${encodeURIComponent(domain)}`} className="underline">
                Сообщить
              </Link>
            </p>
          </CardContent>
        </Card>
      )}
    </div>
  );
}

export default function SearchPage() {
  return (
    <Suspense fallback={<p className="text-sm text-muted-foreground">Загрузка…</p>}>
      <SearchResults />
    </Suspense>
  );
}
