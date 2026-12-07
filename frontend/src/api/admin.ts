// Admin API (backend: app/api/admin.py). Every call sends the key as X-Admin-Key.

export interface DocumentInfo {
  id: number
  name: string
  sha256: string
  created_at: string
  chunk_count: number
}

export interface UploadResult {
  document: DocumentInfo
  created: boolean // false: the same file was already stored, nothing changed
}

export const MAX_UPLOAD_BYTES = 5 * 1024 * 1024 // same limit as the server (MAX_UPLOAD_BYTES)

export class AdminApiError extends Error {
  readonly status: number

  constructor(status: number, message: string) {
    super(message)
    this.name = 'AdminApiError'
    this.status = status
  }
}

/** Client errors (wrong key, bad file) cannot be fixed by retrying; server errors might. */
export function shouldRetry(failureCount: number, error: Error): boolean {
  return !(error instanceof AdminApiError && error.status < 500) && failureCount < 2
}

export async function listDocuments(adminKey: string): Promise<DocumentInfo[]> {
  const response = await fetch('/api/admin/documents', { headers: { 'X-Admin-Key': adminKey } })
  const body = await readJson(response)
  if (!Array.isArray(body) || !body.every(isDocument)) {
    throw new AdminApiError(response.status, 'Unexpected response from the server.')
  }
  return body
}

export async function uploadDocument(adminKey: string, file: File): Promise<UploadResult> {
  const form = new FormData()
  form.append('file', file)
  // No Content-Type here: the browser must add the multipart boundary itself.
  const response = await fetch('/api/admin/documents', {
    method: 'POST',
    headers: { 'X-Admin-Key': adminKey },
    body: form,
  })
  const body = await readJson(response)
  if (!isObject(body) || typeof body.created !== 'boolean' || !isDocument(body.document)) {
    throw new AdminApiError(response.status, 'Unexpected response from the server.')
  }
  return { document: body.document, created: body.created }
}

async function readJson(response: Response): Promise<unknown> {
  const body: unknown = await response.json().catch(() => null)
  if (!response.ok) throw new AdminApiError(response.status, errorMessage(response.status, body))
  return body
}

function errorMessage(status: number, body: unknown): string {
  const detail = isObject(body) && typeof body.detail === 'string' ? body.detail : null
  switch (status) {
    case 401:
      return 'That admin key was not accepted.'
    case 413:
    case 422:
      return detail ? `The file was rejected: ${detail}.` : 'The file was rejected.'
    case 502:
      return 'The embedding service failed. Nothing was saved; please try again.'
    case 503:
      return 'The AI service is not configured on the server.'
    default:
      return `The server returned an error (HTTP ${status}). Please try again.`
  }
}

function isObject(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

function isDocument(value: unknown): value is DocumentInfo {
  return (
    isObject(value) &&
    typeof value.id === 'number' &&
    typeof value.name === 'string' &&
    typeof value.sha256 === 'string' &&
    typeof value.created_at === 'string' &&
    typeof value.chunk_count === 'number'
  )
}
