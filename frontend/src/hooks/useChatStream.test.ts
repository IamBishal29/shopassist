import { act, renderHook, waitFor } from '@testing-library/react'

import { sse, streamOf } from '@/test/streams'

import { useChatStream } from './useChatStream'

const CITATION = { number: 1, document_id: 1, document_name: 'returns.md', chunk_id: 10 }
const DONE = {
  conversation_id: 'c-1',
  kind: 'answer',
  refused: false,
  refusal_reason: null,
  tools_used: [],
}

function sseResponse(...chunks: string[]): Response {
  return new Response(streamOf(...chunks), {
    headers: { 'Content-Type': 'text/event-stream' },
  })
}

const fetchMock = vi.fn<typeof fetch>()

beforeEach(() => {
  fetchMock.mockReset()
  vi.stubGlobal('fetch', fetchMock)
})

afterEach(() => vi.unstubAllGlobals())

function sentBody(call: number): unknown {
  return JSON.parse(String(fetchMock.mock.calls[call][1]?.body))
}

describe('useChatStream', () => {
  it('streams tokens and citations into one assistant message', async () => {
    fetchMock.mockResolvedValue(
      sseResponse(
        sse('token', { text: 'Returns within ' }),
        sse('token', { text: '30 days [1].' }),
        sse('citation', CITATION),
        sse('done', DONE),
      ),
    )
    const { result } = renderHook(() => useChatStream())

    await act(() => result.current.send('  Return window?  '))

    expect(result.current.status).toBe('idle')
    expect(result.current.conversationId).toBe('c-1')
    expect(result.current.messages).toMatchObject([
      { role: 'user', text: 'Return window?' },
      {
        role: 'assistant',
        text: 'Returns within 30 days [1].',
        citations: [CITATION],
        kind: 'answer',
      },
    ])
    expect(sentBody(0)).toEqual({ message: 'Return window?' })
  })

  it('continues the same conversation on the next message', async () => {
    fetchMock.mockImplementation(async () => sseResponse(sse('done', DONE)))
    const { result } = renderHook(() => useChatStream())

    await act(() => result.current.send('first'))
    await act(() => result.current.send('second'))

    expect(sentBody(1)).toEqual({ message: 'second', conversation_id: 'c-1' })
  })

  it('records a hand-off ticket on the assistant message', async () => {
    fetchMock.mockResolvedValue(
      sseResponse(
        sse('token', { text: 'Ticket #7.' }),
        sse('handoff', { ticket_id: 7 }),
        sse('done', { ...DONE, kind: 'handoff', refused: true }),
      ),
    )
    const { result } = renderHook(() => useChatStream())

    await act(() => result.current.send('a person please'))

    expect(result.current.messages[1]).toMatchObject({ kind: 'handoff', ticketId: 7 })
  })

  it('shows a server error event and drops the empty reply', async () => {
    fetchMock.mockResolvedValue(
      sseResponse(sse('error', { code: 'llm_unavailable', message: 'Try again later.' })),
    )
    const { result } = renderHook(() => useChatStream())

    await act(() => result.current.send('hi'))

    expect(result.current.status).toBe('error')
    expect(result.current.error).toBe('Try again later.')
    expect(result.current.messages.map((m) => m.role)).toEqual(['user'])
  })

  it('turns an HTTP error or a cut stream into a readable error', async () => {
    fetchMock.mockResolvedValueOnce(new Response('{}', { status: 422 }))
    fetchMock.mockResolvedValueOnce(sseResponse(sse('token', { text: 'Half' })))
    const { result } = renderHook(() => useChatStream())

    await act(() => result.current.send('x'))
    expect(result.current.error).toMatch(/type a message/)

    await act(() => result.current.send('y'))
    expect(result.current.error).toMatch(/interrupted/)
    expect(result.current.messages.at(-1)).toMatchObject({ role: 'assistant', text: 'Half' })
  })

  it('aborts a running stream, keeps partial text and blocks a second send', async () => {
    fetchMock.mockImplementation(async (_url, init) => {
      const stream = new ReadableStream<Uint8Array>({
        start(controller) {
          controller.enqueue(new TextEncoder().encode(sse('token', { text: 'Partial' })))
          init?.signal?.addEventListener('abort', () =>
            controller.error(new DOMException('Aborted', 'AbortError')),
          )
        },
      })
      return new Response(stream, { headers: { 'Content-Type': 'text/event-stream' } })
    })
    const { result } = renderHook(() => useChatStream())

    let pending: Promise<void> = Promise.resolve()
    act(() => {
      pending = result.current.send('long question')
    })
    await waitFor(() => expect(result.current.messages[1]?.text).toBe('Partial'))
    await act(() => result.current.send('impatient second message'))
    expect(fetchMock).toHaveBeenCalledTimes(1)

    act(() => result.current.abort())
    await act(() => pending)

    expect(fetchMock.mock.calls[0][1]?.signal?.aborted).toBe(true)
    expect(result.current.status).toBe('idle')
    expect(result.current.messages[1].text).toBe('Partial')
  })
})
