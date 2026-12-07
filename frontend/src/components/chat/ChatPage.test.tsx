import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'

import type { ChatMessage, ChatStatus } from '@/hooks/useChatStream'
import { useChatStream } from '@/hooks/useChatStream'

import { ChatPage } from './ChatPage'

vi.mock('@/hooks/useChatStream', () => ({ useChatStream: vi.fn() }))

const send = vi.fn<(text: string) => Promise<void>>()
const abort = vi.fn()

function setChat(
  messages: ChatMessage[] = [],
  status: ChatStatus = 'idle',
  error: string | null = null,
) {
  vi.mocked(useChatStream).mockReturnValue({
    messages,
    status,
    error,
    conversationId: null,
    send,
    abort,
  })
}

const user = (id: string, text: string): ChatMessage => ({ id, role: 'user', text, citations: [] })

beforeEach(() => {
  send.mockReset().mockResolvedValue()
  abort.mockReset()
  setChat()
})

describe('ChatPage', () => {
  it('sends on Enter, keeps Shift+Enter as a new line and clears the input', async () => {
    render(<ChatPage />)
    const input = screen.getByRole('textbox', { name: 'Message' })

    await userEvent.type(input, 'Refund time?{Shift>}{Enter}{/Shift}please')
    expect(send).not.toHaveBeenCalled()
    await userEvent.keyboard('{Enter}')

    expect(send).toHaveBeenCalledWith('Refund time?\nplease')
    expect(input).toHaveValue('')
    expect(input).toHaveFocus()
  })

  it('disables Send for an empty message and offers example questions', async () => {
    render(<ChatPage />)

    expect(screen.getByRole('button', { name: 'Send' })).toBeDisabled()
    await userEvent.click(screen.getByRole('button', { name: 'Where is my order 1035?' }))

    expect(send).toHaveBeenCalledWith('Where is my order 1035?')
  })

  it('shows citation chips grouped by document', () => {
    setChat([
      user('m1', 'Refund time?'),
      {
        id: 'm2',
        role: 'assistant',
        text: 'Refunds take 5 business days [1].',
        kind: 'answer',
        citations: [
          { number: 1, document_id: 3, document_name: 'returns-and-refunds.md', chunk_id: 9 },
          { number: 2, document_id: 4, document_name: 'payments.md', chunk_id: 12 },
          { number: 3, document_id: 3, document_name: 'returns-and-refunds.md', chunk_id: 10 },
        ],
      },
    ])
    render(<ChatPage />)

    const sources = screen.getByRole('list', { name: 'Sources' })
    expect(within(sources).getByText('Returns and refunds')).toBeInTheDocument()
    // One chip per document, numbers grouped in order of first use.
    expect(
      within(sources)
        .getAllByRole('listitem')
        .map((li) => li.textContent),
    ).toEqual(['[1, 3] Returns and refunds', '[2] Payments'])
    expect(screen.getByRole('log', { name: 'Conversation' })).toHaveTextContent(
      'You said: Refund time?',
    )
  })

  it('makes a hand-off visibly different, with its ticket number', () => {
    setChat([
      user('m1', 'A person please'),
      {
        id: 'm2',
        role: 'assistant',
        text: 'I passed your question on.',
        kind: 'handoff',
        ticketId: 34,
        citations: [],
      },
    ])
    render(<ChatPage />)

    expect(screen.getByText('Passed to our support team')).toBeInTheDocument()
    expect(screen.getByText('Ticket #34')).toBeInTheDocument()
  })

  it('marks the streaming reply busy and lets the user stop it', async () => {
    setChat(
      [user('m1', 'Hi'), { id: 'm2', role: 'assistant', text: '', citations: [] }],
      'streaming',
    )
    render(<ChatPage />)

    expect(screen.getByText('ShopAssist is typing').closest('article')).toHaveAttribute(
      'aria-busy',
      'true',
    )
    expect(screen.getByRole('textbox', { name: 'Message' })).toBeEnabled()
    await userEvent.click(screen.getByRole('button', { name: 'Stop' }))

    expect(abort).toHaveBeenCalledOnce()
  })

  it('announces errors', () => {
    setChat([user('m1', 'Hi')], 'error', 'The assistant is unavailable.')
    render(<ChatPage />)

    expect(screen.getByRole('alert')).toHaveTextContent('The assistant is unavailable.')
  })
})
