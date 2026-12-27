"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";

import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { api, errorMessage } from "@/lib/api";
import type { Dispute } from "@/lib/types";

export default function DisputePage() {
  const params = useParams<{ id: string }>();
  const [dispute, setDispute] = useState<Dispute | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [checking, setChecking] = useState(false);

  useEffect(() => {
    api<Dispute>(`/disputes/${params.id}/`)
      .then(setDispute)
      .catch((err) => setError(errorMessage(err)));
  }, [params.id]);

  async function check() {
    setChecking(true);
    setNotice(null);
    setError(null);
    try {
      const data = await api<Dispute & { verified: boolean }>(`/disputes/${params.id}/check/`, { method: "POST" });
      setDispute(data);
      setNotice(data.verified ? "Владение подтверждено. Модератор рассмотрит оспаривание." : "DNS-запись пока не найдена. Проверка может занять время.");
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setChecking(false);
    }
  }

  if (error && !dispute) {
    return (
      <Alert variant="destructive">
        <AlertDescription>{error}</AlertDescription>
      </Alert>
    );
  }
  if (!dispute) return <p className="text-sm text-muted-foreground">Загрузка…</p>;

  return (
    <Card>
      <CardHeader>
        <CardTitle>Оспаривание</CardTitle>
        <CardDescription className="flex flex-wrap items-center gap-2">
          {dispute.identifier} <Badge variant="secondary">{dispute.status_label}</Badge>
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        {notice && (
          <Alert>
            <AlertDescription>{notice}</AlertDescription>
          </Alert>
        )}
        {error && (
          <Alert variant="destructive">
            <AlertDescription>{error}</AlertDescription>
          </Alert>
        )}

        {dispute.status === "verifying" && (
          <>
            <p>Чтобы подтвердить, что сайт ваш, добавьте в DNS TXT-запись:</p>
            <dl className="grid gap-2 rounded-md border bg-background p-4 text-sm">
              <dt className="font-medium">Имя записи</dt>
              <dd>
                <code className="break-all">{dispute.record_name}</code>
              </dd>
              <dt className="font-medium">Значение</dt>
              <dd>
                <code className="break-all">{dispute.record_value}</code>
              </dd>
            </dl>
            <p className="text-sm text-muted-foreground">
              Срок действия кода: до {new Date(dispute.expires_at).toLocaleString("ru-RU")}. Запись может появиться в DNS
              не сразу.
            </p>
            <Button onClick={check} disabled={checking}>
              {checking ? "Проверяем…" : "Проверить запись"}
            </Button>
          </>
        )}
        {dispute.status === "verified" && <p>Владение подтверждено. Модератор рассмотрит оспаривание.</p>}
        {dispute.status === "accepted" && <p>Оспаривание принято. Сообщение скрыто.</p>}
        {dispute.status === "rejected" && <p>Оспаривание отклонено. Публикация сохранена.</p>}
        {dispute.status === "expired" && <p>Срок подтверждения истёк. Можно подать оспаривание заново.</p>}

        <p className="text-sm">
          <Link href={`/reports/${dispute.report_slug}`} className="underline">
            Вернуться к сообщению
          </Link>
        </p>
      </CardContent>
    </Card>
  );
}
