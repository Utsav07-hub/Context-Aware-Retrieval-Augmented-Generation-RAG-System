import type {
  ChatRequest,
  ChatResponse,
  HealthResponse,
  Source,
} from "./types";

const DEFAULT_API_BASE_URL =
  "https://context-aware-retrieval-augmented.onrender.com";
const configuredApiBaseUrl = process.env.NEXT_PUBLIC_API_URL?.trim();
export const API_BASE_URL = (
  configuredApiBaseUrl || DEFAULT_API_BASE_URL
).replace(/\/+$/, "");

if (
  process.env.NODE_ENV === "production" &&
  /^https?:\/\/(localhost|127\.0\.0\.1)(:\d+)?$/i.test(API_BASE_URL)
) {
  throw new Error("NEXT_PUBLIC_API_URL must not target localhost in production.");
}
const DEFAULT_TIMEOUT_MS = 30000;
const uploadKeys = new WeakMap<File, string>();

export class ApiError extends Error {
  status?: number;
  constructor(message: string, status?: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

/**
 * Wraps fetch so that network failures (backend not running) and non-2xx
 * responses both surface as a friendly ApiError instead of a raw stack trace.
 */
async function request<T>(path: string, init?: RequestInit, timeoutMs: number | null = DEFAULT_TIMEOUT_MS): Promise<T> {
  let res: Response;
  const controller = new AbortController();
  const timeout = timeoutMs === null ? undefined : setTimeout(() => controller.abort(), timeoutMs);
  const abortFromCaller = () => controller.abort(init?.signal?.reason);
  init?.signal?.addEventListener("abort", abortFromCaller, { once: true });
  try {
    res = await fetch(`${API_BASE_URL}${path}`, { ...init, signal: controller.signal });
  } catch (error) {
    if (error instanceof Error && error.name === "AbortError") {
      throw new ApiError("The RAG backend took too long to respond. It may be waking up; please try again.");
    }
    throw new ApiError(
      "Couldn't connect to the RAG backend. Make sure the FastAPI server is running at " +
        API_BASE_URL +
        "."
    );
  } finally {
    if (timeout !== undefined) clearTimeout(timeout);
    init?.signal?.removeEventListener("abort", abortFromCaller);
  }

  if (!res.ok) {
    let detail = "";
    try {
      const body = await res.json();
      detail =
        typeof body?.detail === "string"
          ? body.detail
          : JSON.stringify(body?.detail ?? body);
    } catch {
      // response wasn't JSON, ignore
    }
    throw new ApiError(
      detail || `Request failed (${res.status}). Please try again.`,
      res.status
    );
  }

  return res.json() as Promise<T>;
}

export function healthCheck(): Promise<HealthResponse> {
  return request<HealthResponse>("/api/health");
}

export function addYouTubeSource(url: string): Promise<Source> {
  return request<Source>("/api/sources/youtube", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ url }),
  }, null);
}

export function uploadSource(file: File): Promise<Source> {
  const formData = new FormData();
  formData.append("file", file);
  let idempotencyKey = uploadKeys.get(file);
  if (!idempotencyKey) {
    idempotencyKey = crypto.randomUUID();
    uploadKeys.set(file, idempotencyKey);
  }
  return request<Source>("/api/sources/upload", {
    method: "POST",
    headers: { "Idempotency-Key": idempotencyKey },
    body: formData,
  }, null);
}

export function askQuestion(
  sourceId: string,
  question: string
): Promise<ChatResponse> {
  const payload: ChatRequest = { source_id: sourceId, question };
  return request<ChatResponse>("/api/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export async function getSources(): Promise<Source[]> {
  const data = await request<Source[] | { sources: Source[] }>("/api/sources");
  return Array.isArray(data) ? data : data.sources ?? [];
}
