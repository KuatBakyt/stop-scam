"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";

import { Alert, AlertDescription } from "@/components/ui/alert";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { api, errorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";

export default function VerifyEmailPage() {
  const params = useParams<{ token: string }>();
  const { refresh } = useAuth();
  const [state, setState] = useState<{ ok: boolean; message: string } | null>(null);

  useEffect(() => {
    api("/auth/verify-email/", { method: "POST", json: { token: params.token } })
      .then(async () => {
        await refresh();
        setState({ ok: true, message: "Email подтверждён. Теперь можно отправлять сообщения." });
      })
      .catch((err) => setState({ ok: false, message: errorMessage(err) }));
  }, [params.token, refresh]);

  return (
    <Card className="mx-auto max-w-md">
      <CardHeader>
        <CardTitle>Подтверждение email</CardTitle>
      </CardHeader>
      <CardContent className="space-y-4">
        {state === null && <p className="text-sm text-muted-foreground">Проверяем ссылку…</p>}
        {state && (
          <Alert variant={state.ok ? "default" : "destructive"}>
            <AlertDescription>{state.message}</AlertDescription>
          </Alert>
        )}
        <p className="text-sm">
          <Link href="/login" className="underline">
            Перейти ко входу
          </Link>
        </p>
      </CardContent>
    </Card>
  );
}
