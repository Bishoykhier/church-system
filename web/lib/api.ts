export type FieldErrors = Record<string, string[]>;

export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly detail: string | null,
    readonly fields: FieldErrors,
  ) {
    super(detail ?? `Request failed with status ${status}`);
  }
}

function cookie(name: string) {
  const match = document.cookie.match(new RegExp(`(?:^|; )${name}=([^;]*)`));
  return match ? decodeURIComponent(match[1]) : null;
}

async function toError(response: Response) {
  const data = await response.json().catch(() => null);
  if (!data || typeof data !== "object" || Array.isArray(data)) {
    return new ApiError(response.status, null, {});
  }
  const { detail, non_field_errors: general, ...fields } = data as Record<string, unknown>;
  const message = typeof detail === "string" ? detail : Array.isArray(general) ? general[0] : null;
  return new ApiError(response.status, message, fields as FieldErrors);
}

type Options = { joinToken?: string };

async function send<T>(method: string, path: string, body?: unknown, options: Options = {}) {
  const headers: Record<string, string> = {
    Accept: "application/json",
    "Accept-Language": document.documentElement.lang,
  };
  const isUpload = body instanceof FormData;
  // The browser sets the content type of an upload itself, including its boundary.
  if (body !== undefined && !isUpload) headers["Content-Type"] = "application/json";
  if (options.joinToken) headers["X-Join-Token"] = options.joinToken;
  if (method !== "GET") {
    if (!cookie("csrftoken")) await fetch("/api/auth/csrf/", { credentials: "same-origin" });
    headers["X-CSRFToken"] = cookie("csrftoken") ?? "";
  }

  let response: Response;
  try {
    response = await fetch(`/api${path}`, {
      method,
      headers,
      credentials: "same-origin",
      body: body === undefined ? undefined : isUpload ? body : JSON.stringify(body),
    });
  } catch {
    throw new ApiError(0, null, {});
  }
  if (!response.ok) throw await toError(response);
  // A success can have an empty body, whatever its status.
  const text = await response.text();
  return (text ? JSON.parse(text) : null) as T;
}

export const api = {
  get: <T>(path: string, options?: Options) => send<T>("GET", path, undefined, options),
  post: <T>(path: string, body?: unknown, options?: Options) =>
    send<T>("POST", path, body ?? {}, options),
  patch: <T>(path: string, body: unknown) => send<T>("PATCH", path, body),
  delete: (path: string) => send<null>("DELETE", path),
};
