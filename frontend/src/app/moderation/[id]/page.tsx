"use client";

import { useParams } from "next/navigation";
import { useEffect, useState, type FormEvent } from "react";

import { FormField } from "@/components/form-field";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import { Textarea } from "@/components/ui/textarea";
import { api, API_BASE, errorMessage, fieldError } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";
import { MODERATION_ACTIONS, type ModerationReport } from "@/lib/types";

export default function ModerationReportPage() {
  const params = useParams<{ id: string }>();
  const { user, loading } = useAuth();
  const [report, setReport] = useState<ModerationReport | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [action, setAction] = useState("");
  const [reason, setReason] = useState("");
  const [actionError, setActionError] = useState<string | undefined>();
  const [submitting, setSubmitting] = useState(false);

  function load() {
    api<ModerationReport>(`/moderation/reports/${params.id}/`)
      .then(setReport)
      .catch((err) => setError(errorMessage(err)));
  }

  useEffect(() => {
    if (user?.is_moderator) load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user, params.id]);

  async function submitAction(event: FormEvent) {
    event.preventDefault();
    setActionError(undefined);
    setSubmitting(true);
    try {
      const updated = await api<ModerationReport>(`/moderation/reports/${params.id}/actions/`, {
        method: "POST",
        json: { action, reason },
      });
      setReport(updated);
      setAction("");
      setReason("");
    } catch (err) {
      setActionError(fieldError(err, "action") ?? errorMessage(err));
    } finally {
      setSubmitting(false);
    }
  }

  if (loading) return <p className="text-sm text-muted-foreground">Загрузка…</p>;
  if (!user?.is_moderator) {
    return (
      <Alert variant="destructive">
        <AlertDescription>Раздел доступен только модераторам.</AlertDescription>
      </Alert>
    );
  }
  if (error) {
    return (
      <Alert variant="destructive">
        <AlertDescription>{error}</AlertDescription>
      </Alert>
    );
  }
  if (!report) return <p className="text-sm text-muted-foreground">Загрузка…</p>;

  return (
    <div className="space-y-6">
      <Card>
        <CardHeader>
          <CardTitle className="text-2xl">{report.identifier}</CardTitle>
          <CardDescription className="flex flex-wrap items-center gap-2">
            {report.category} · {new Date(report.created_at).toLocaleString("ru-RU")}
            <Badge variant="secondary">{report.status_label}</Badge>
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-2 text-sm">
          <p className="whitespace-pre-line">{report.description}</p>
          {report.event_date && <p>Дата события: {new Date(report.event_date).toLocaleDateString("ru-RU")}</p>}
          {report.loss_amount_kzt && <p>Сумма: {report.loss_amount_kzt} ₸</p>}
          <p className="text-muted-foreground">Отправитель: {report.reporter_email ?? "аноним"}</p>
          {report.hidden_reason && <p>Причина скрытия: {report.hidden_reason}</p>}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Материалы</CardTitle>
        </CardHeader>
        <CardContent>
          {report.evidence.length === 0 && <p className="text-sm text-muted-foreground">Материалов нет.</p>}
          <ul className="space-y-2 text-sm">
            {report.evidence.map((item) => (
              <li key={item.id}>
                <a href={`${API_BASE}${item.url}`} target="_blank" rel="noopener noreferrer" className="underline">
                  Открыть файл ({item.mime_type}, {Math.round(item.size_bytes / 1024)} КБ)
                </a>
              </li>
            ))}
          </ul>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Жалобы ({report.flags.length})</CardTitle>
        </CardHeader>
        <CardContent className="space-y-2 text-sm">
          {report.flags.length === 0 && <p className="text-muted-foreground">Жалоб нет.</p>}
          {report.flags.map((flag, index) => (
            <p key={index}>
              {flag.reason} · {new Date(flag.created_at).toLocaleString("ru-RU")}
              {flag.comment && <span className="block text-muted-foreground">{flag.comment}</span>}
            </p>
          ))}
        </CardContent>
      </Card>

      {report.dispute && (
        <Card>
          <CardHeader>
            <CardTitle>Оспаривание</CardTitle>
            <CardDescription>
              Статус: {report.dispute.status_label}
              {report.dispute.verified_at && <> · владение подтверждено {new Date(report.dispute.verified_at).toLocaleString("ru-RU")}</>}
            </CardDescription>
          </CardHeader>
          <CardContent className="whitespace-pre-line text-sm">{report.dispute.statement}</CardContent>
        </Card>
      )}

      <Card>
        <CardHeader>
          <CardTitle>Решение</CardTitle>
          <CardDescription>Причина обязательна для отклонения, скрытия, запроса уточнения и решения по оспариванию.</CardDescription>
        </CardHeader>
        <form onSubmit={submitAction} noValidate>
          <CardContent className="space-y-4">
            <FormField id="action" label="Действие" error={actionError}>
              <select
                id="action"
                value={action}
                onChange={(event) => setAction(event.target.value)}
                required
                className="h-9 w-full rounded-md border border-input bg-transparent px-3 text-sm shadow-xs"
              >
                <option value="">Выберите действие</option>
                {MODERATION_ACTIONS.map((item) => (
                  <option key={item.value} value={item.value}>
                    {item.label}
                  </option>
                ))}
              </select>
            </FormField>
            <FormField id="reason" label="Причина">
              <Textarea id="reason" rows={3} maxLength={500} value={reason} onChange={(event) => setReason(event.target.value)} />
            </FormField>
          </CardContent>
          <CardFooter>
            <Button type="submit" disabled={submitting || !action}>
              {submitting ? "Сохраняем…" : "Сохранить решение"}
            </Button>
          </CardFooter>
        </form>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>История</CardTitle>
        </CardHeader>
        <CardContent className="space-y-2 text-sm">
          {report.history.length === 0 && <p className="text-muted-foreground">Решений пока нет.</p>}
          {report.history.map((item, index) => (
            <p key={index}>
              {new Date(item.created_at).toLocaleString("ru-RU")} · {item.action_label} · {item.moderator_email}
              {item.reason && <span className="block text-muted-foreground">{item.reason}</span>}
            </p>
          ))}
        </CardContent>
      </Card>
    </div>
  );
}
