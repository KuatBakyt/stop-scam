# Структура базы данных Stop Scam

Связанные документы: `TECHNICAL_SPECIFICATION.md`, `ARCHITECTURE.md`, `API_SPECIFICATION.md`.

Все первичные ключи — UUID, кроме справочников. Числовые ID не используются в публичных адресах. Типы указаны для PostgreSQL 16.

## 1. Сущности

### 1.1. `users` (Django `User`, расширение)

| Поле | Тип | Ограничения | Примечание |
|---|---|---|---|
| id | uuid | PK | |
| email | citext | UNIQUE, NOT NULL | Регистронезависимый |
| password | varchar(128) | NOT NULL | Хеш Django |
| is_email_verified | boolean | NOT NULL, default false | |
| role | varchar(16) | NOT NULL, default `user` | `user`, `moderator`, `admin` |
| is_active | boolean | NOT NULL, default true | |
| two_factor_enabled | boolean | NOT NULL, default false | Обязательно для `moderator` и `admin` |
| created_at | timestamptz | NOT NULL | |
| last_login_at | timestamptz | NULL | |

### 1.2. `categories`

| Поле | Тип | Ограничения |
|---|---|---|
| id | smallint | PK |
| code | varchar(32) | UNIQUE, NOT NULL |
| name_ru | varchar(120) | NOT NULL |
| name_kk | varchar(120) | NULL (заполняется по мере перевода) |
| is_active | boolean | NOT NULL, default true |
| sort_order | smallint | NOT NULL, default 0 |

Начальные значения: предоплата, фишинг, поддельный магазин, аренда, работа и вакансии, инвестиционное предложение, звонок или сообщение, другое.

### 1.3. `identifiers`

Идентификатор объекта проверки (домен, телефон, username, email). Один идентификатор может иметь много сообщений.

| Поле | Тип | Ограничения | Примечание |
|---|---|---|---|
| id | uuid | PK | |
| type | varchar(16) | NOT NULL | `domain`, `phone`, `username`, `email` |
| normalized_value | varchar(255) | NULL | Для `domain` — нормализованный домен, открытый |
| value_hmac | char(64) | NULL | Для остальных типов — HMAC-SHA256 нормализованного значения. Открытое значение не хранится |
| masked_display | varchar(64) | NULL | Маска для интерфейса модератора; публично не используется в фазе 0 |
| created_at | timestamptz | NOT NULL | |

**Ограничения:**

- `CHECK (type IN ('domain','phone','username','email'))`
- `CHECK ((type = 'domain') = (normalized_value IS NOT NULL))`
- `CHECK ((type <> 'domain') = (value_hmac IS NOT NULL))`
- `UNIQUE (type, normalized_value)` для доменов
- `UNIQUE (type, value_hmac)` для остальных типов

**Примечание по доменам:** домен сайта не является персональным идентификатором человека, но может указывать на частное лицо (например, личный сайт). Публикация доменов тоже требует проверки юристом. См. `OPEN_QUESTIONS.md`.

### 1.4. `reports`

Сообщение о схеме.

| Поле | Тип | Ограничения | Примечание |
|---|---|---|---|
| id | uuid | PK | Используется в адресах модерации |
| slug | varchar(24) | UNIQUE, NOT NULL | Случайный непредсказуемый идентификатор для публичных адресов `/reports/{slug}` |
| identifier_id | uuid | FK → identifiers.id, NOT NULL | ON DELETE RESTRICT |
| category_id | smallint | FK → categories.id, NOT NULL | |
| reporter_id | uuid | FK → users.id, NULL | ON DELETE SET NULL (аноним при удалении аккаунта) |
| description | text | NOT NULL, CHECK length 10–2000 | |
| event_date | date | NULL | Не позже текущей даты |
| loss_amount_kzt | numeric(14,2) | NULL, CHECK ≥ 0 | Без реквизитов |
| status | varchar(24) | NOT NULL | См. раздел 3 |
| hidden_reason | varchar(255) | NULL | |
| moderated_by | uuid | FK → users.id, NULL | |
| published_at | timestamptz | NULL | Заполняется при публикации |
| created_at | timestamptz | NOT NULL | |
| updated_at | timestamptz | NOT NULL | |

**Ограничения:**

- `CHECK (status IN ('pending','in_review','published','disputed','hidden','rejected','archived'))`
- `CHECK (status <> 'published' OR published_at IS NOT NULL)`
- `CHECK (moderated_by IS NULL OR moderated_by <> reporter_id)` — модератор не модерирует собственное сообщение

### 1.5. `evidence`

Материалы, приложенные к сообщению. Доступны только модераторам.

| Поле | Тип | Ограничения | Примечание |
|---|---|---|---|
| id | uuid | PK | |
| report_id | uuid | FK → reports.id, NOT NULL | ON DELETE CASCADE |
| storage_key | varchar(128) | UNIQUE, NOT NULL | Случайный ключ, не исходное имя |
| mime_type | varchar(64) | NOT NULL, IN ('image/jpeg','image/png','application/pdf') | Определено по содержимому |
| size_bytes | integer | NOT NULL, CHECK ≤ 10485760 | 10 МБ |
| sha256 | char(64) | NOT NULL | Целостность |
| review_status | varchar(16) | NOT NULL, default `pending` | `pending`, `accepted`, `rejected` |
| uploaded_at | timestamptz | NOT NULL | |
| delete_after | timestamptz | NOT NULL | Срок хранения (уточняется юристом) |

### 1.6. `flags` (жалобы на публикацию)

| Поле | Тип | Ограничения |
|---|---|---|
| id | uuid | PK |
| report_id | uuid | FK → reports.id, NOT NULL, ON DELETE CASCADE |
| reporter_id | uuid | FK → users.id, NULL (анонимная жалоба допустима) |
| reason | varchar(32) | NOT NULL (`inaccurate`, `personal_data`, `spam`, `other`) |
| comment | varchar(500) | NULL |
| ip_hash | char(64) | NULL | HMAC IP для лимитов, не сам IP |
| created_at | timestamptz | NOT NULL |

**Индекс:** `(report_id, created_at)`.

### 1.7. `disputes` (оспаривания)

| Поле | Тип | Ограничения | Примечание |
|---|---|---|---|
| id | uuid | PK | |
| report_id | uuid | FK → reports.id, NOT NULL, ON DELETE CASCADE | |
| requester_id | uuid | FK → users.id, NULL | |
| status | varchar(16) | NOT NULL | `submitted`, `verifying`, `verified`, `rejected`, `resolved` |
| statement | text | NOT NULL, CHECK length 20–2000 | |
| ownership_method | varchar(16) | NULL | `dns` для доменов |
| ownership_token | varchar(64) | NULL | Код для DNS-записи |
| ownership_verified_at | timestamptz | NULL | |
| contact_encrypted | bytea | NULL | Контакт заявителя, зашифрован |
| created_at | timestamptz | NOT NULL | |
| resolved_at | timestamptz | NULL | |

**Ограничения:**

- `CHECK (status <> 'verified' OR ownership_verified_at IS NOT NULL)` — для доменов оспаривание считается проверенным только после DNS.
- Частичный уникальный индекс: одно активное оспаривание на сообщение — `UNIQUE (report_id) WHERE status IN ('submitted','verifying','verified')`.

### 1.8. `moderation_actions`

Решения модераторов. Записи не изменяются и не удаляются.

| Поле | Тип | Ограничения |
|---|---|---|
| id | uuid | PK |
| moderator_id | uuid | FK → users.id, NOT NULL, ON DELETE RESTRICT |
| report_id | uuid | FK → reports.id, NULL, ON DELETE SET NULL |
| dispute_id | uuid | FK → disputes.id, NULL, ON DELETE SET NULL |
| action | varchar(32) | NOT NULL |
| reason | varchar(500) | NULL |
| created_at | timestamptz | NOT NULL |

Допустимые `action`: `publish`, `reject`, `hide`, `unhide`, `request_info`, `merge_duplicate`, `dispute_accept`, `dispute_reject`, `ban_user`, `unban_user`.

### 1.9. `audit_log`

Журнал всех значимых действий в системе (включая доступ к материалам).

| Поле | Тип | Ограничения | Примечание |
|---|---|---|---|
| id | bigint | PK, identity | Последовательность для порядка |
| actor_id | uuid | NULL | Пустой для системных действий |
| action | varchar(48) | NOT NULL | Например `evidence.view`, `report.publish` |
| object_type | varchar(32) | NOT NULL | |
| object_id | uuid | NULL | |
| metadata | jsonb | NOT NULL, default `{}` | Без персональных данных |
| ip_hash | char(64) | NULL | |
| created_at | timestamptz | NOT NULL | |

**Защита:**

- Права приложения на таблицу: только `INSERT` и `SELECT`. `UPDATE` и `DELETE` запрещены на уровне роли БД.
- Триггер `BEFORE UPDATE OR DELETE` выбрасывает исключение (второй уровень защиты).

## 2. Связи

```
users 1──* reports (reporter_id)
identifiers 1──* reports
categories 1──* reports
reports 1──* evidence
reports 1──* flags
reports 1──* disputes
reports 1──* moderation_actions
disputes 1──* moderation_actions
users 1──* moderation_actions (moderator_id)
```

## 3. Жизненный цикл статуса сообщения

```
pending ──▶ in_review ──▶ published ──▶ archived
   │            │             │  ▲
   │            ▼             ▼  │
   │        rejected      disputed
   │                          │
   └──────────────────────▶ hidden
```

Правила переходов реализуются в сервисном слое приложения, а также проверяются тестами. Прямой `UPDATE status` из интерфейса администратора запрещён: переход возможен только через действие модератора, которое пишет запись в `moderation_actions`.

## 4. Правила удаления

| Событие | Что происходит |
|---|---|
| Удаление аккаунта пользователя | `reports.reporter_id` → NULL; сообщения сохраняются как анонимные; аккаунт не восстанавливается |
| Удаление сообщения по решению или сроку | `evidence` удаляется каскадно; файлы удаляются задачей по расписанию; `moderation_actions` сохраняются с `report_id` = NULL |
| Истёк срок хранения материала | Файл удаляется, запись `evidence` помечается; ссылка на `storage_key` удаляется |
| Удаление идентификатора | Запрещено, если есть сообщения (`RESTRICT`). Идентификатор архивируется через статус сообщений |

## 5. Индексы

| Таблица | Индекс | Назначение |
|---|---|---|
| identifiers | `UNIQUE (type, normalized_value)` WHERE type = 'domain' | Поиск домена |
| identifiers | `UNIQUE (type, value_hmac)` WHERE type <> 'domain' | Поиск по HMAC (фаза 1) |
| reports | `(identifier_id, status, published_at DESC)` | Карточка домена, последние публикации |
| reports | `(status, created_at)` | Очередь модерации |
| reports | `(category_id, created_at)` | Статистика по категориям |
| evidence | `(report_id)` | Материалы сообщения |
| flags | `(report_id, created_at)` | Жалобы на публикацию |
| disputes | `(report_id, status)` | Активные оспаривания |
| audit_log | `(object_type, object_id, created_at)` | Журнал по объекту |
| audit_log | `(actor_id, created_at)` | Журнал по пользователю |
| moderation_actions | `(report_id, created_at)` | История решений по сообщению |

## 6. Потенциальные проблемы производительности

- Частые подсчёты по `reports` для страницы домена — кэшировать на 5 минут, сбрасывать при публикации или скрытии.
- Очередь модерации растёт — пагинация по `created_at`, не `OFFSET` на больших таблицах.
- `audit_log` растёт быстро — партиционирование по месяцам при объёме свыше нескольких миллионов записей.
- Полнотекстовый поиск по описаниям не нужен в фазе 0; добавлять при росте.

## 7. Что сознательно не включено в схему фазы 0

- `votes` — голосования отложены до антифрод-механизма (фаза 1).
- `comments` — исключены из MVP: комментарии к обвинениям увеличивают нагрузку на модерацию и юридический риск.
- Таблица `phone_numbers` в открытом виде — не создаётся; только HMAC.
- Таблица `bank_accounts` или `cards` — не создаётся; реквизиты не хранятся.

Для фазы 1 в схему добавляется таблица `votes` с уникальным ограничением `(report_id, user_id)` и правилами защиты от накрутки.

## 8. Миграции и тестовые данные

- Миграции Django, каждая с описанием.
- Тестовые данные — только вымышленные домены и номера (например, из зарезервированных диапазонов). Реальные номера в тестах не используются.
- Для проверки прав и журнала — отдельные тесты, которые пытаются выполнить запрещённые операции.
