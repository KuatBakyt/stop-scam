export type AuthUser = {
  email: string;
  role: string;
  is_email_verified: boolean;
  is_moderator: boolean;
};

export type Category = {
  code: string;
  name_ru: string;
  name_kk: string | null;
};

export type SearchResult = {
  query: { type: string; normalized: string | null };
  result: {
    status: "found" | "not_found" | "unsupported";
    message?: string;
    published_count?: number;
    last_published_at?: string;
    categories?: { code: string; name: string; count: number }[];
    disclaimer?: string;
  };
};

export type PublicReport = {
  slug: string;
  identifier: string;
  category: string;
  category_code: string;
  description: string;
  event_date: string | null;
  published_at: string | null;
  status: string;
  status_label: string;
  has_evidence: boolean;
  can_dispute: boolean;
};

export type MyReport = {
  slug: string;
  identifier: string;
  category: string;
  status: string;
  status_label: string;
  created_at: string;
  published_at: string | null;
};

export type Dispute = {
  id: string;
  report_slug: string;
  identifier: string;
  status: string;
  status_label: string;
  statement: string;
  record_name: string;
  record_value: string;
  expires_at: string;
  verified_at: string | null;
  decided_at: string | null;
  created_at: string;
};

export type ModerationQueueItem = {
  id: string;
  identifier: string;
  category: string;
  status: string;
  status_label: string;
  created_at: string;
  flags_count: number;
  evidence_count: number;
};

export type ModerationReport = {
  id: string;
  slug: string;
  identifier: string;
  category: string;
  description: string;
  event_date: string | null;
  loss_amount_kzt: string | null;
  status: string;
  status_label: string;
  hidden_reason: string | null;
  created_at: string;
  published_at: string | null;
  reporter_email: string | null;
  evidence: { id: string; mime_type: string; size_bytes: number; url: string }[];
  flags: { reason: string; comment: string; created_at: string }[];
  history: { action: string; action_label: string; moderator_email: string; reason: string; created_at: string }[];
  dispute: Dispute | null;
};

export const MODERATION_ACTIONS = [
  { value: "publish", label: "Опубликовать" },
  { value: "reject", label: "Отклонить" },
  { value: "request_info", label: "Запросить уточнение" },
  { value: "hide", label: "Скрыть" },
  { value: "unhide", label: "Вернуть в публикацию" },
  { value: "dispute_accept", label: "Оспаривание принято" },
  { value: "dispute_reject", label: "Оспаривание отклонено" },
] as const;

export const FLAG_REASONS = [
  { value: "inaccurate", label: "Неточная информация" },
  { value: "personal_data", label: "Есть личные данные" },
  { value: "spam", label: "Спам или реклама" },
  { value: "other", label: "Другое" },
] as const;
