import { useCallback, useEffect, useReducer, useRef } from 'react'

import { ChatApiError, streamChat } from '@/api/chat'
import type { AnswerKind, ChatEvent, ChatRequest, Citation } from '@/api/types'

export interface ChatMessage {
  id: string
  role: 'user' | 'assistant'
  text: string
  citations: Citation[]
  kind?: AnswerKind
  ticketId?: number
}

export type ChatStatus = 'idle' | 'streaming' | 'error'

export interface ChatState {
  messages: ChatMessage[]
  status: ChatStatus
  error: string | null
  conversationId: string | null
}

type Action =
  | { type: 'start'; userId: string; assistantId: string; text: string }
  | { type: 'event'; id: string; event: ChatEvent }
  | { type: 'fail'; id: string; message: string }
  | { type: 'stop'; id: string }

const initialState: ChatState = { messages: [], status: 'idle', error: null, conversationId: null }

const CONNECTION_LOST = 'The connection was interrupted. Please try again.'
const UNREACHABLE = 'Could not reach the assistant. Check your connection and try again.'

export function chatReducer(state: ChatState, action: Action): ChatState {
  switch (action.type) {
    case 'start':
      return {
        ...state,
        status: 'streaming',
        error: null,
        messages: [
          ...state.messages,
          { id: action.userId, role: 'user', text: action.text, citations: [] },
          { id: action.assistantId, role: 'assistant', text: '', citations: [] },
        ],
      }
    case 'event':
      return applyEvent(state, action.id, action.event)
    case 'fail':
      return { ...dropIfEmpty(state, action.id), status: 'error', error: action.message }
    case 'stop':
      return { ...dropIfEmpty(state, action.id), status: 'idle' }
  }
}

function applyEvent(state: ChatState, id: string, event: ChatEvent): ChatState {
  const update = (patch: (m: ChatMessage) => Partial<ChatMessage>): ChatState => ({
    ...state,
    messages: state.messages.map((m) => (m.id === id ? { ...m, ...patch(m) } : m)),
  })
  switch (event.type) {
    case 'token':
      return update((m) => ({ text: m.text + event.text }))
    case 'citation':
      return update((m) => ({ citations: [...m.citations, event.citation] }))
    case 'handoff':
      return update(() => ({ ticketId: event.ticketId }))
    case 'done':
      return {
        ...update(() => ({ kind: event.done.kind })),
        status: 'idle',
        conversationId: event.done.conversation_id,
      }
    case 'error':
      return chatReducer(state, { type: 'fail', id, message: event.message })
  }
}

/** Remove the assistant placeholder when nothing arrived; keep partial text otherwise. */
function dropIfEmpty(state: ChatState, id: string): ChatState {
  return {
    ...state,
    messages: state.messages.filter((m) => m.id !== id || m.text !== ''),
  }
}

/** Stream chat replies from POST /chat/stream; one request at a time, cancellable. */
export function useChatStream() {
  const [state, dispatch] = useReducer(chatReducer, initialState)
  // A ref, not state: a double click arrives before React re-renders with "streaming".
  const controllerRef = useRef<AbortController | null>(null)
  const nextId = useRef(0)

  const send = useCallback(
    async (text: string): Promise<void> => {
      const message = text.trim()
      if (!message || controllerRef.current) return
      const controller = new AbortController()
      controllerRef.current = controller
      const assistantId = `m${++nextId.current}`
      dispatch({ type: 'start', userId: `m${++nextId.current}`, assistantId, text: message })

      const request: ChatRequest = { message }
      if (state.conversationId) request.conversation_id = state.conversationId
      let finished = false
      try {
        for await (const event of streamChat(request, controller.signal)) {
          dispatch({ type: 'event', id: assistantId, event })
          finished ||= event.type === 'done' || event.type === 'error'
        }
        if (!finished) dispatch({ type: 'fail', id: assistantId, message: CONNECTION_LOST })
      } catch (error) {
        if (controller.signal.aborted) dispatch({ type: 'stop', id: assistantId })
        else {
          const message = error instanceof ChatApiError ? error.message : UNREACHABLE
          dispatch({ type: 'fail', id: assistantId, message })
        }
      } finally {
        if (controllerRef.current === controller) controllerRef.current = null
      }
    },
    [state.conversationId],
  )

  const abort = useCallback(() => controllerRef.current?.abort(), [])

  // Leaving the page cancels the request instead of leaking an open connection.
  useEffect(() => () => controllerRef.current?.abort(), [])

  return {
    messages: state.messages,
    status: state.status,
    error: state.error,
    conversationId: state.conversationId,
    send,
    abort,
  }
}
