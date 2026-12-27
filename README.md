# Stop Scam — бэкенд

Монолит на Django и DRF. Описание: `../stop-scam-docs/` (ТЗ, архитектура, схема БД, API).

## Запуск для разработки

1. Поднять PostgreSQL:

   ```
   docker compose up -d db
   ```

   База доступна на `localhost:55432` (порт 5432 на этой машине занят).

2. Создать окружение и установить зависимости:

   ```
   python -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt
   ```

3. Задать переменные окружения (или скопировать `.env.example` в `.env`):

   ```
   DJANGO_DEBUG=1
   DATABASE_URL=postgres://stopscam:stopscam@localhost:55432/stopscam
   ```

4. Миграции и тесты:

   ```
   python manage.py migrate
   python manage.py test
   ```

5. Запуск:

   ```
   python manage.py runserver
   ```

## Реализовано

- Модели: `accounts.User`, `catalog.Category` (с начальными категориями), `search.Identifier`, `reports.Report`, `audit.AuditLog`.
- Журнал `audit_log` защищён триггером PostgreSQL: `UPDATE` и `DELETE` запрещены.
- Нормализация доменов и определение типа идентификатора (`search/normalization.py`).
- API: `GET /api/v1/health`, `GET /api/v1/categories`, `GET /api/v1/search?q=`.
- Формат ошибок по `API_SPECIFICATION.md` (`error.code`, `message`, `fields`, `request_id`).
- Поиск показывает только опубликованные сообщения (`published`, `disputed`).

## Ещё не реализовано (следующие шаги)

- Регистрация, подтверждение email, вход, 2FA для персонала.
- Отправка сообщений, загрузка материалов, проверка файлов.
- Модерация (действия модератора), жалобы, оспаривание через DNS.
- Поиск по телефонам, username и email (фаза 1).
- Отдельная роль БД с правами только `INSERT` и `SELECT` на `audit_log` (настраивается при развёртывании).
