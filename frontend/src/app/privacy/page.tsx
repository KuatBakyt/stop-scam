import { DraftNotice } from "@/components/draft-notice";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";

export default function PrivacyPage() {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Политика конфиденциальности</CardTitle>
      </CardHeader>
      <CardContent className="space-y-4">
        <DraftNotice />
        <ul className="list-disc space-y-2 pl-5 text-sm">
          <li>Для регистрации собираем email и пароль (пароль хранится в виде хеша).</li>
          <li>Для сообщений сохраняем адрес сайта, категорию, описание, дату и сумму, если вы их указали, и приложенные материалы.</li>
          <li>Материалы доступны только модераторам и хранятся не дольше срока, который будет указан после юридической проверки.</li>
          <li>Действия модераторов и доступ к материалам записываются в журнал.</li>
          <li>Адреса IP в журнале хранятся в виде хеша, не в открытом виде.</li>
          <li>Чтобы запросить доступ, исправление или удаление данных, напишите по контакту, который будет указан при публикации.</li>
        </ul>
      </CardContent>
    </Card>
  );
}
