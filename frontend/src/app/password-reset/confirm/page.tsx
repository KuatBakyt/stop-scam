"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useState, type FormEvent } from "react";

import { FormField } from "@/components/form-field";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { ApiError, api, errorMessage, fieldError } from "@/lib/api";

function ConfirmForm() {
  const params = useSearchParams();
  const uid = params.get("uid") ?? "";
  const token = params.get("token") ?? "";
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [passwordError, setPasswordError] = useState<string | undefined>();
  const [done, setDone] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    setPasswordError(undefined);
    if (password !== confirm) {
      setError("Пароли не совпадают.");
      return;
    }
    setSubmitting(true);
    try {
      const data = await api<{ detail: string }>("/auth/password-reset/confirm/", {
        method: "POST",
        json: { uid, token, password },
      });
      setDone(data.detail);
    } catch (err) {
      setError(errorMessage(err));
      if (err instanceof ApiError) setPasswordError(fieldError(err, "password"));
    } finally {
      setSubmitting(false);
    }
  }

  if (done) {
    return (
      <Alert>
        <AlertDescription>
          {done}{" "}
          <Link href="/login" className="underline">
            Войти
          </Link>
        </AlertDescription>
      </Alert>
    );
  }

  return (
    <form onSubmit={handleSubmit} noValidate>
      <CardContent className="space-y-4">
        {error && (
          <Alert variant="destructive">
            <AlertDescription>{error}</AlertDescription>
          </Alert>
        )}
        <FormField id="password" label="Новый пароль" error={passwordError}>
          <Input
            id="password"
            type="password"
            autoComplete="new-password"
            required
            value={password}
            onChange={(event) => setPassword(event.target.value)}
          />
        </FormField>
        <FormField id="confirm" label="Повторите пароль">
          <Input
            id="confirm"
            type="password"
            autoComplete="new-password"
            required
            value={confirm}
            onChange={(event) => setConfirm(event.target.value)}
          />
        </FormField>
      </CardContent>
      <CardFooter>
        <Button type="submit" disabled={submitting || !uid || !token}>
          {submitting ? "Сохраняем…" : "Сохранить пароль"}
        </Button>
      </CardFooter>
    </form>
  );
}

export default function PasswordResetConfirmPage() {
  return (
    <Card className="mx-auto max-w-md">
      <CardHeader>
        <CardTitle>Новый пароль</CardTitle>
      </CardHeader>
      <Suspense fallback={<CardContent>Загрузка…</CardContent>}>
        <ConfirmForm />
      </Suspense>
    </Card>
  );
}
