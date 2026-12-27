"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { api, errorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";
import type { ModerationQueueItem } from "@/lib/types";

export default function ModerationQueuePage() {
  const { user, loading } = useAuth();
  const [items, setItems] = useState<ModerationQueueItem[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!user?.is_moderator) return;
    api<ModerationQueueItem[]>("/moderation/reports/")
      .then(setItems)
      .catch((err) => setError(errorMessage(err)));
  }, [user]);

  if (loading) return <p className="text-sm text-muted-foreground">Загрузка…</p>;
  if (!user?.is_moderator) {
    return (
      <Alert variant="destructive">
        <AlertDescription>Раздел доступен только модераторам.</AlertDescription>
      </Alert>
    );
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Очередь модерации</CardTitle>
      </CardHeader>
      <CardContent className="space-y-4">
        {error && (
          <Alert variant="destructive">
            <AlertDescription>{error}</AlertDescription>
          </Alert>
        )}
        {items && items.length === 0 && <p className="text-sm text-muted-foreground">Очередь пуста.</p>}
        <ul className="divide-y">
          {items?.map((item) => (
            <li key={item.id} className="flex flex-wrap items-center justify-between gap-2 py-3">
              <div>
                <Link href={`/moderation/${item.id}`} className="font-medium underline">
                  {item.identifier}
                </Link>
                <p className="text-sm text-muted-foreground">
                  {item.category} · {new Date(item.created_at).toLocaleString("ru-RU")} · материалов:{" "}
                  {item.evidence_count} · жалоб: {item.flags_count}
                </p>
              </div>
              <Badge variant="secondary">{item.status_label}</Badge>
            </li>
          ))}
        </ul>
      </CardContent>
    </Card>
  );
}
