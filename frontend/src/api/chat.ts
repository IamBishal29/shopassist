import { readSseEvents, type RawSseEvent } from './sse'
import type { ChatEvent, ChatRequest, Citation, DoneData } from './types'

export class ChatApiError extends Error {
  readonly status: number

  constructor(status: number, message: string) {
    super(message)
    this.name = 'ChatApiError'
    this.status = status
  }
}

/** POST a message and yield typed events until the server closes the stream. */
export async function* streamChat(
  request: ChatRequest,
  signal?: AbortSignal,
): AsyncGenerator<ChatEvent> {
  // EventSource can only GET: a JSON body needs fetch + ReadableStream.
  const response = await fetch('/api/chat/stream', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Accept: 'text/event-stream' },
    body: JSON.stringify(request),
    signal,
  })
  if (!response.ok || !response.body) {
    throw new ChatApiError(response.status, await errorMessage(response))
  }
  for await (const raw of readSseEvents(response.body)) {
    const event = toChatEvent(raw)
    if (event) yield event // unknown or malformed events are skipped, never trusted
  }
}

async function errorMessage(response: Response): Promise<string> {
  if (response.status === 422) return 'Please type a message (up to 1000 characters).'
  return `The assistant is unavailable (HTTP ${response.status}). Please try again.`
}

type Json = Record<string, unknown>

export function toChatEvent(raw: RawSseEvent): ChatEvent | null {
  let data: unknown
  try {
    data = JSON.parse(raw.data)
  } catch {
    return null
  }
  if (!isObject(data)) return null
  switch (raw.event) {
    case 'token':
      return typeof data.text === 'string' ? { type: 'token', text: data.text } : null
    case 'citation':
      return isCitation(data) ? { type: 'citation', citation: data } : null
    case 'handoff':
      return typeof data.ticket_id === 'number'
        ? { type: 'handoff', ticketId: data.ticket_id }
        : null
    case 'done':
      return isDone(data) ? { type: 'done', done: data } : null
    case 'error':
      return typeof data.code === 'string' && typeof data.message === 'string'
        ? { type: 'error', code: data.code, message: data.message }
        : null
    default:
      return null
  }
}

function isObject(value: unknown): value is Json {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

function isCitation(d: Json): d is Json & Citation {
  return (
    typeof d.number === 'number' &&
    typeof d.document_id === 'number' &&
    typeof d.document_name === 'string' &&
    typeof d.chunk_id === 'number'
  )
}

const KINDS = ['answer', 'clarify', 'refusal', 'handoff']

function isDone(d: Json): d is Json & DoneData {
  return (
    typeof d.conversation_id === 'string' &&
    typeof d.kind === 'string' &&
    KINDS.includes(d.kind) &&
    typeof d.refused === 'boolean' &&
    Array.isArray(d.tools_used)
  )
}
