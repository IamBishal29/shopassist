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

export type TicketReason = 'user_request' | 'max_steps' | 'ungrounded' | 'no_answer'

export interface Ticket {
  id: number
  reason: TicketReason
  status: 'open' | 'closed'
  question: string // redacted on the server
  conversation_id: string | null
  created_at: string
}

export interface ConversationSummary {
  id: string
  started_at: string
  last_message_at: string
  message_count: number
  preview: string // first customer message, redacted on the server
  ticket_ids: number[]
}

/** A keyset page: send `next_cursor` back as `cursor` for older items; null = the end. */
export interface Page<T> {
  items: T[]
  next_cursor: number | null
}

export function listTickets(adminKey: string, cursor?: number): Promise<Page<Ticket>> {
  return getPage(adminKey, '/api/admin/tickets?status=open&limit=20', cursor, isTicket)
}

export function listConversations(
  adminKey: string,
  cursor?: number,
): Promise<Page<ConversationSummary>> {
  return getPage(adminKey, '/api/admin/conversations?limit=20', cursor, isConversation)
}

async function getPage<T>(
  adminKey: string,
  url: string,
  cursor: number | undefined,
  isItem: (value: unknown) => value is T,
): Promise<Page<T>> {
  const full = cursor === undefined ? url : `${url}&cursor=${cursor}`
  const response = await fetch(full, { headers: { 'X-Admin-Key': adminKey } })
  const body = await readJson(response)
  if (
    !isObject(body) ||
    !Array.isArray(body.items) ||
    !body.items.every(isItem) ||
    !(body.next_cursor === null || typeof body.next_cursor === 'number')
  ) {
    throw new AdminApiError(response.status, 'Unexpected response from the server.')
  }
  return { items: body.items, next_cursor: body.next_cursor }
}

const REASONS = ['user_request', 'max_steps', 'ungrounded', 'no_answer']

function isTicket(value: unknown): value is Ticket {
  return (
    isObject(value) &&
    typeof value.id === 'number' &&
    typeof value.reason === 'string' &&
    REASONS.includes(value.reason) &&
    (value.status === 'open' || value.status === 'closed') &&
    typeof value.question === 'string' &&
    (value.conversation_id === null || typeof value.conversation_id === 'string') &&
    typeof value.created_at === 'string'
  )
}

function isConversation(value: unknown): value is ConversationSummary {
  return (
    isObject(value) &&
    typeof value.id === 'string' &&
    typeof value.started_at === 'string' &&
    typeof value.last_message_at === 'string' &&
    typeof value.message_count === 'number' &&
    typeof value.preview === 'string' &&
    Array.isArray(value.ticket_ids) &&
    value.ticket_ids.every((id) => typeof id === 'number')
  )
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
