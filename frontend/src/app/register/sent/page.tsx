import Link from "next/link";

import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";

export default function RegisterSentPage() {
  return (
    <Card className="mx-auto max-w-md">
      <CardHeader>
        <CardTitle>Проверьте почту</CardTitle>
      </CardHeader>
      <CardContent className="space-y-3 text-sm">
        <p>
          Если адрес ещё не зарегистрирован, на него отправлено письмо со ссылкой для подтверждения. Ссылка действует
          24 часа.
        </p>
        <p className="text-muted-foreground">Письма нет? Проверьте папку «Спам».</p>
        <p>
          <Link href="/login" className="underline">
            Перейти ко входу
          </Link>
        </p>
      </CardContent>
    </Card>
  );
}
