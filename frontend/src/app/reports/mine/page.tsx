"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";

import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { api, errorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";
import type { MyReport } from "@/lib/types";

function MyReportsList() {
  const params = useSearchParams();
  const { user, loading } = useAuth();
  const [reports, setReports] = useState<MyReport[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!user) return;
    api<MyReport[]>("/me/reports/")
      .then(setReports)
      .catch((err) => setError(errorMessage(err)));
  }, [user]);

  if (!loading && !user) {
    return (
      <Alert>
        <AlertDescription>
          <Link href="/login" className="underline">
            Войдите
          </Link>
          , чтобы видеть свои сообщения.
        </AlertDescription>
      </Alert>
    );
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Мои сообщения</CardTitle>
      </CardHeader>
      <CardContent className="space-y-4">
        {params.get("sent") && (
          <Alert>
            <AlertDescription>Сообщение принято и будет проверено модератором.</AlertDescription>
          </Alert>
        )}
        {error && (
          <Alert variant="destructive">
            <AlertDescription>{error}</AlertDescription>
          </Alert>
        )}
        {reports && reports.length === 0 && <p className="text-sm text-muted-foreground">Вы ещё не отправляли сообщений.</p>}
        <ul className="divide-y">
          {reports?.map((report) => (
            <li key={report.slug} className="flex flex-wrap items-center justify-between gap-2 py-3">
              <div>
                <p className="font-medium">{report.identifier}</p>
                <p className="text-sm text-muted-foreground">
                  {report.category} · {new Date(report.created_at).toLocaleString("ru-RU")}
                </p>
              </div>
              <Badge variant="secondary">{report.status_label}</Badge>
            </li>
          ))}
        </ul>
        <Link href="/reports/new" className="inline-block text-sm underline">
          Сообщить о схеме
        </Link>
      </CardContent>
    </Card>
  );
}

export default function MyReportsPage() {
  return (
    <Suspense fallback={<p className="text-sm text-muted-foreground">Загрузка…</p>}>
      <MyReportsList />
    </Suspense>
  );
}
