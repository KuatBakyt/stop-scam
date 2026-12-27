"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useEffect, useState, type FormEvent } from "react";

import { FormField } from "@/components/form-field";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { ApiError, api, errorMessage, fieldError } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";
import { FLAG_REASONS, type PublicReport } from "@/lib/types";

export default function ReportPage() {
  const params = useParams<{ slug: string }>();
  const router = useRouter();
  const { user } = useAuth();
  const [report, setReport] = useState<PublicReport | null>(null);
  const [notFound, setNotFound] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const [disputeText, setDisputeText] = useState("");
  const [disputeError, setDisputeError] = useState<string | undefined>();
  const [reason, setReason] = useState("");
  const [comment, setComment] = useState("");
  const [honeypot, setHoneypot] = useState("");
  const [flagError, setFlagError] = useState<string | undefined>();

  useEffect(() => {
    api<PublicReport>(`/reports/${params.slug}/`)
      .then(setReport)
      .catch((err) => {
        if (err instanceof ApiError && err.status === 404) setNotFound(true);
        else setError(errorMessage(err));
      });
  }, [params.slug]);

  async function submitDispute(event: FormEvent) {
    event.preventDefault();
    setDisputeError(undefined);
    setError(null);
    try {
      const dispute = await api<{ id: string }>(`/reports/${params.slug}/disputes/`, {
        method: "POST",
        json: { statement: disputeText },
      });
      router.push(`/disputes/${dispute.id}`);
    } catch (err) {
      setDisputeError(fieldError(err, "statement") ?? errorMessage(err));
    }
  }

  async function submitFlag(event: FormEvent) {
    event.preventDefault();
    setFlagError(undefined);
    setNotice(null);
    try {
      const data = await api<{ detail: string }>(`/reports/${params.slug}/flags/`, {
        method: "POST",
        json: { reason, comment, website: honeypot },
      });
      setNotice(data.detail);
      setReason("");
      setComment("");
    } catch (err) {
      setFlagError(fieldError(err, "reason") ?? errorMessage(err));
    }
  }

  if (notFound) {
    return (
      <Alert>
        <AlertDescription>Сообщение не найдено или ещё не опубликовано.</AlertDescription>
      </Alert>
    );
  }

  if (!report) {
    return error ? (
      <Alert variant="destructive">
        <AlertDescription>{error}</AlertDescription>
      </Alert>
    ) : (
      <p className="text-sm text-muted-foreground">Загрузка…</p>
    );
  }

  return (
    <div className="space-y-6">
      <Card>
        <CardHeader>
          <CardTitle className="text-2xl">{report.identifier}</CardTitle>
          <CardDescription className="flex flex-wrap items-center gap-2">
            {report.category}
            {report.published_at && <> · опубликовано {new Date(report.published_at).toLocaleString("ru-RU")}</>}
            {report.status === "disputed" && <Badge variant="secondary">Оспаривается</Badge>}
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <p className="whitespace-pre-line">{report.description}</p>
          {report.event_date && (
            <p className="text-sm">Дата события: {new Date(report.event_date).toLocaleDateString("ru-RU")}</p>
          )}
          {report.has_evidence && (
            <p className="text-sm text-muted-foreground">К сообщению приложены материалы. Они видны только модераторам.</p>
          )}
          <Alert>
            <AlertDescription>Сообщение пользователя, а не установленный факт.</AlertDescription>
          </Alert>
        </CardContent>
      </Card>

      {report.can_dispute && user && (
        <Card>
          <CardHeader>
            <CardTitle>Это ваш сайт?</CardTitle>
            <CardDescription>
              Если сообщение описывает ваш сайт неверно, оспорьте его. Понадобится DNS TXT-запись.
            </CardDescription>
          </CardHeader>
          <form onSubmit={submitDispute} noValidate>
            <CardContent className="space-y-4">
              <FormField id="statement" label="Почему сообщение неверно" error={disputeError} hint="От 20 до 2000 символов.">
                <Textarea
                  id="statement"
                  rows={4}
                  minLength={20}
                  maxLength={2000}
                  value={disputeText}
                  onChange={(event) => setDisputeText(event.target.value)}
                />
              </FormField>
            </CardContent>
            <CardFooter>
              <Button type="submit">Оспорить</Button>
            </CardFooter>
          </form>
        </Card>
      )}

      <Card>
        <CardHeader>
          <CardTitle>Пожаловаться</CardTitle>
          <CardDescription>Жалоба не скрывает сообщение автоматически. Её рассмотрит модератор.</CardDescription>
        </CardHeader>
        <form onSubmit={submitFlag} noValidate>
          <CardContent className="space-y-4">
            {notice && (
              <Alert>
                <AlertDescription>{notice}</AlertDescription>
              </Alert>
            )}
            <FormField id="reason" label="Причина" error={flagError}>
              <select
                id="reason"
                value={reason}
                onChange={(event) => setReason(event.target.value)}
                required
                className="h-9 w-full rounded-md border border-input bg-transparent px-3 text-sm shadow-xs"
              >
                <option value="">Выберите причину</option>
                {FLAG_REASONS.map((item) => (
                  <option key={item.value} value={item.value}>
                    {item.label}
                  </option>
                ))}
              </select>
            </FormField>
            <FormField id="comment" label="Комментарий (необязательно)">
              <Textarea id="comment" rows={3} maxLength={500} value={comment} onChange={(event) => setComment(event.target.value)} />
            </FormField>
            <div aria-hidden="true" className="hidden">
              <Input tabIndex={-1} autoComplete="off" value={honeypot} onChange={(event) => setHoneypot(event.target.value)} />
            </div>
          </CardContent>
          <CardFooter>
            <Button type="submit" variant="outline">
              Отправить жалобу
            </Button>
          </CardFooter>
        </form>
      </Card>

      {!user && (
        <p className="text-sm text-muted-foreground">
          <Link href="/login" className="underline">
            Войдите
          </Link>
          , чтобы оспорить сообщение.
        </p>
      )}
    </div>
  );
}
