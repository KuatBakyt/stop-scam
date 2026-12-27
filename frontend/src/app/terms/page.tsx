import { DraftNotice } from "@/components/draft-notice";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";

export default function TermsPage() {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Пользовательское соглашение</CardTitle>
      </CardHeader>
      <CardContent className="space-y-4">
        <DraftNotice />
        <ul className="list-disc space-y-2 pl-5 text-sm">
          <li>Сервис не заменяет полицию, банк или суд и не даёт юридических заключений.</li>
          <li>Отсутствие сообщений о сайте не означает, что сайт безопасен.</li>
          <li>Вы отвечаете за содержание своих сообщений и подтверждаете, что не публикуете чужие личные данные.</li>
          <li>Администрация может отклонить, скрыть или не опубликовать сообщение.</li>
        </ul>
      </CardContent>
    </Card>
  );
}
