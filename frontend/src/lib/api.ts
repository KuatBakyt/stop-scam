export type FieldErrors = Record<string, string[]>;

export class ApiError extends Error {
  status: number;
  code: string;
  fields: FieldErrors;

  constructor(status: number, code: string, message: string, fields: FieldErrors) {
    super(message);
    this.status = status;
    this.code = code;
    this.fields = fields;
  }
}

type ApiOptions = Omit<RequestInit, "body"> & { json?: unknown; body?: BodyInit | null };

const SAFE_METHODS = ["GET", "HEAD", "OPTIONS"];

export const API_BASE = "";

function getCookie(name: string): string | null {
  const row = document.cookie.split("; ").find((item) => item.startsWith(`${name}=`));
  return row ? decodeURIComponent(row.slice(name.length + 1)) : null;
}

export async function ensureCsrfCookie(): Promise<void> {
  await fetch("/api/v1/auth/csrf/", { credentials: "same-origin" });
}

export async function api<T = unknown>(path: string, options: ApiOptions = {}): Promise<T> {
  const method = (options.method ?? "GET").toUpperCase();
  const headers = new Headers(options.headers);
  let body: BodyInit | null | undefined = options.body;

  if (options.json !== undefined) {
    headers.set("Content-Type", "application/json");
    body = JSON.stringify(options.json);
  }

  if (!SAFE_METHODS.includes(method)) {
    let token = getCookie("csrftoken");
    if (!token) {
      await ensureCsrfCookie();
      token = getCookie("csrftoken");
    }
    if (token) headers.set("X-CSRFToken", token);
  }

  const init: ApiOptions = { ...options };
  delete init.json;
  const response = await fetch(`${API_BASE}/api/v1${path}`, {
    ...init,
    method,
    headers,
    body,
    credentials: "same-origin",
  });

  if (response.status === 204) return undefined as T;

  const data = await response.json().catch(() => null);
  if (!response.ok) {
    const error = data?.error ?? {};
    throw new ApiError(
      response.status,
      error.code ?? "error",
      error.message ?? "Что-то пошло не так. Попробуйте позже.",
      error.fields ?? {},
    );
  }
  return data as T;
}

export function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return "Нет связи с сервером. Проверьте подключение и попробуйте снова.";
}

export function fieldError(error: unknown, field: string): string | undefined {
  if (error instanceof ApiError) return error.fields[field]?.[0];
  return undefined;
}
