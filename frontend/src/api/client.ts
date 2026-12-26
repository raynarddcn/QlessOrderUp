/**
 * Typed fetch wrapper for the OrderUp API.
 *
 * Every request goes through here so that the session cookie, the JSON
 * headers and the error shape stay consistent across the whole app.
 */

export class ApiError extends Error {
  readonly status: number
  readonly code: string
  readonly details: Record<string, unknown>

  constructor(status: number, code: string, message: string, details: Record<string, unknown> = {}) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
    this.details = details
  }
}

interface ErrorBody {
  error?: { code?: string; message?: string; details?: Record<string, unknown> }
}

async function request<T>(
  method: string,
  path: string,
  body?: unknown,
  fresh = false,
): Promise<T> {
  // A FormData body has to keep its own content type, otherwise the browser
  // does not send the file boundary.
  const isForm = typeof FormData !== 'undefined' && body instanceof FormData

  const response = await fetch(path, {
    method,
    credentials: 'include',
    // The catalogue of words changes when a file is edited, so it is never
    // served from the browser's cache.
    cache: fresh ? 'no-store' : 'default',
    headers:
      body === undefined || isForm
        ? { Accept: 'application/json' }
        : { Accept: 'application/json', 'Content-Type': 'application/json' },
    body: body === undefined ? undefined : isForm ? body : JSON.stringify(body),
  })

  if (response.status === 204) return undefined as T

  const text = await response.text()
  const payload = text ? (JSON.parse(text) as unknown) : null

  if (!response.ok) {
    const err = (payload as ErrorBody | null)?.error
    throw new ApiError(
      response.status,
      err?.code ?? 'http_error',
      err?.message ?? `Request failed with status ${response.status}`,
      err?.details ?? {},
    )
  }

  return payload as T
}

export const api = {
  get: <T>(path: string) => request<T>('GET', path),
  /** A GET that must not come from the browser's cache. */
  fresh: <T>(path: string) => request<T>('GET', path, undefined, true),
  post: <T>(path: string, body?: unknown) => request<T>('POST', path, body),
  patch: <T>(path: string, body?: unknown) => request<T>('PATCH', path, body),
  delete: <T>(path: string) => request<T>('DELETE', path),
}
