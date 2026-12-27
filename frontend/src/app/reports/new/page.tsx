"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState, type FormEvent } from "react";

import { FormField } from "@/components/form-field";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { ApiError, api, errorMessage, fieldError } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";
import type { Category } from "@/lib/types";

type FieldErrors = Record<string, string | undefined>;

function NewReportForm() {
  const router = useRouter();
  const params = useSearchParams();
  const { user, loading } = useAuth();

  const [categories, setCategories] = useState<Category[]>([]);
  const [identifier, setIdentifier] = useState(params.get("identifier") ?? "");
  const [category, setCategory] = useState("");
  const [description, setDescription] = useState("");
  const [eventDate, setEventDate] = useState("");
  const [lossAmount, setLossAmount] = useState("");
  const [files, setFiles] = useState<FileList | null>(null);
  const [confirmRights, setConfirmRights] = useState(false);
  const [acceptRules, setAcceptRules] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [fieldErrors, setFieldErrors] = useState<FieldErrors>({});
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    api<Category[]>("/categories/").then(setCategories).catch(() => setCategories([]));
  }, []);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    setFieldErrors({});

    const formData = new FormData();
    formData.append("identifier", identifier);
    formData.append("category", category);
    formData.append("description", description);
    if (eventDate) formData.append("event_date", eventDate);
    if (lossAmount) formData.append("loss_amount", lossAmount);
    formData.append("confirm_rights", String(confirmRights));
    formData.append("accept_rules", String(acceptRules));
    Array.from(files ?? []).forEach((file) => formData.append("evidence", file));

    setSubmitting(true);
    try {
      await api("/reports/", { method: "POST", body: formData });
      router.push("/reports/mine?sent=1");
    } catch (err) {
      setError(errorMessage(err));
      if (err instanceof ApiError) {
        setFieldErrors({
          identifier: fieldError(err, "identifier"),
          category: fieldError(err, "category"),
          description: fieldError(err, "description"),
          event_date: fieldError(err, "event_date"),
          loss_amount: fieldError(err, "loss_amount"),
          evidence: fieldError(err, "evidence"),
          confirm_rights: fieldError(err, "confirm_rights"),
          accept_rules: fieldError(err, "accept_rules"),
        });
      }
    } finally {
      setSubmitting(false);
    }
  }

  if (!loading && !user) {
    return (
      <Alert>
        <AlertDescription>
          Чтобы сообщить о схеме, <Link href="/login" className="underline">войдите</Link> или{" "}
          <Link href="/register" className="underline">зарегистрируйтесь</Link>.
        </AlertDescription>
      </Alert>
    );
  }

  if (user && !user.is_email_verified) {
    return (
      <Alert>
        <AlertDescription>
          Подтвердите email, чтобы отправлять сообщения. Ссылка для подтверждения пришла при регистрации.
        </AlertDescription>
      </Alert>
    );
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Сообщить о схеме</CardTitle>
        <CardDescription>
          Сообщение проверит модератор. До публикации оно не видно другим пользователям. Пока принимаем сообщения
          только о сайтах.
        </CardDescription>
      </CardHeader>
      <form onSubmit={handleSubmit} noValidate>
        <CardContent className="space-y-5">
          {error && (
            <Alert variant="destructive">
              <AlertDescription>{error}</AlertDescription>
            </Alert>
          )}

          <FormField id="identifier" label="Адрес сайта" error={fieldErrors.identifier} hint="Например: example.kz">
            <Input
              id="identifier"
              value={identifier}
              onChange={(event) => setIdentifier(event.target.value)}
              autoComplete="off"
              autoCapitalize="off"
              spellCheck={false}
              required
            />
          </FormField>

          <FormField id="category" label="Категория" error={fieldErrors.category}>
            <select
              id="category"
              value={category}
              onChange={(event) => setCategory(event.target.value)}
              required
              className="h-9 w-full rounded-md border border-input bg-transparent px-3 text-sm shadow-xs"
            >
              <option value="">Выберите категорию</option>
              {categories.map((item) => (
                <option key={item.code} value={item.code}>
                  {item.name_ru}
                </option>
              ))}
            </select>
          </FormField>

          <FormField
            id="description"
            label="Что произошло"
            error={fieldErrors.description}
            hint="От 10 до 2000 символов. Не указывайте ИИН, номера карт и другие личные данные."
          >
            <Textarea
              id="description"
              rows={6}
              value={description}
              onChange={(event) => setDescription(event.target.value)}
              minLength={10}
              maxLength={2000}
              required
            />
          </FormField>

          <div className="grid gap-5 sm:grid-cols-2">
            <FormField id="event_date" label="Дата события (необязательно)" error={fieldErrors.event_date}>
              <Input
                id="event_date"
                type="date"
                value={eventDate}
                onChange={(event) => setEventDate(event.target.value)}
              />
            </FormField>
            <FormField
              id="loss_amount"
              label="Сумма ущерба, тенге (необязательно)"
              error={fieldErrors.loss_amount}
              hint="Только сумма, без реквизитов."
            >
              <Input
                id="loss_amount"
                inputMode="decimal"
                value={lossAmount}
                onChange={(event) => setLossAmount(event.target.value)}
              />
            </FormField>
          </div>

          <FormField
            id="evidence"
            label="Материалы (необязательно)"
            error={fieldErrors.evidence}
            hint="До 5 файлов: JPEG, PNG или PDF, каждый не больше 10 МБ. Видны только модератору. Метаданные фотографий удаляются."
          >
            <Input
              id="evidence"
              type="file"
              multiple
              accept="image/jpeg,image/png,application/pdf"
              onChange={(event) => setFiles(event.target.files)}
            />
          </FormField>

          <div className="space-y-3">
            <div className="flex items-start gap-2">
              <Checkbox
                id="confirm_rights"
                checked={confirmRights}
                onCheckedChange={(checked) => setConfirmRights(checked === true)}
              />
              <Label htmlFor="confirm_rights" className="font-normal leading-snug">
                Я описываю свой опыт и не публикую чужие личные данные
              </Label>
            </div>
            {fieldErrors.confirm_rights && (
              <p role="alert" className="text-sm text-red-600">
                {fieldErrors.confirm_rights}
              </p>
            )}
            <div className="flex items-start gap-2">
              <Checkbox
                id="accept_rules"
                checked={acceptRules}
                onCheckedChange={(checked) => setAcceptRules(checked === true)}
              />
              <Label htmlFor="accept_rules" className="font-normal leading-snug">
                Я согласен с{" "}
                <Link href="/rules" className="underline">
                  правилами публикации
                </Link>
              </Label>
            </div>
            {fieldErrors.accept_rules && (
              <p role="alert" className="text-sm text-red-600">
                {fieldErrors.accept_rules}
              </p>
            )}
          </div>
        </CardContent>
        <CardFooter>
          <Button type="submit" disabled={submitting}>
            {submitting ? "Отправляем…" : "Отправить на модерацию"}
          </Button>
        </CardFooter>
      </form>
    </Card>
  );
}

export default function NewReportPage() {
  return (
    <Suspense fallback={<p className="text-sm text-muted-foreground">Загрузка…</p>}>
      <NewReportForm />
    </Suspense>
  );
}
