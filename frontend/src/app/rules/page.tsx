import { DraftNotice } from "@/components/draft-notice";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";

export default function RulesPage() {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Правила публикации</CardTitle>
      </CardHeader>
      <CardContent className="space-y-4">
        <DraftNotice />
        <ul className="list-disc space-y-2 pl-5 text-sm">
          <li>Публикуются сообщения пользователей о схемах, а не установленные факты.</li>
          <li>Публикуются только домены сайтов. Телефоны, username и email пока не принимаются.</li>
          <li>Нельзя указывать ИИН, номера банковских карт и счетов, адреса, фотографии людей без согласия, переписку с личными данными.</li>
          <li>Каждое сообщение проверяет модератор. До публикации оно не видно другим пользователям.</li>
          <li>Владелец сайта может оспорить публикацию через DNS-запись.</li>
          <li>Сообщения с ложными обвинениями или сводящие личные счёты не публикуются.</li>
        </ul>
      </CardContent>
    </Card>
  );
}
