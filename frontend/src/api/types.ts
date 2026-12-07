// Wire types for POST /chat/stream (backend: app/services/chat.py answer_events).

export type AnswerKind = 'answer' | 'clarify' | 'refusal' | 'handoff'

export interface Citation {
  number: number
  document_id: number
  document_name: string
  chunk_id: number
}

export interface DoneData {
  conversation_id: string
  kind: AnswerKind
  refused: boolean
  refusal_reason: string | null
  tools_used: string[]
}

export type ChatEvent =
  | { type: 'token'; text: string }
  | { type: 'citation'; citation: Citation }
  | { type: 'handoff'; ticketId: number }
  | { type: 'done'; done: DoneData }
  | { type: 'error'; code: string; message: string }

export interface ChatRequest {
  message: string
  conversation_id?: string
}
