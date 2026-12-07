import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import type { ReactElement } from 'react'

import type { ConversationSummary, Ticket } from '@/api/admin'

import { OpenTickets, RecentConversations } from './ActivityTables'

const ticket = (id: number, question: string): Ticket => ({
  id,
  reason: 'user_request',
  status: 'open',
  question,
  conversation_id: 'f8d9e46c-3496-436b-a405-c64aa7583cbd',
  created_at: '2026-12-07T10:00:00Z',
})

const fetchMock = vi.fn<typeof fetch>()
const guard = <T,>(request: Promise<T>) => request

function renderWithQuery(ui: ReactElement) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(<QueryClientProvider client={client}>{ui}</QueryClientProvider>)
}

beforeEach(() => {
  fetchMock.mockReset()
  vi.stubGlobal('fetch', fetchMock)
})
afterEach(() => vi.unstubAllGlobals())

describe('OpenTickets', () => {
  it('loads the next page with the cursor and appends it', async () => {
    fetchMock
      .mockResolvedValueOnce(
        Response.json({ items: [ticket(9, 'A person please')], next_cursor: 9 }),
      )
      .mockResolvedValueOnce(
        Response.json({ items: [ticket(4, 'Broken item')], next_cursor: null }),
      )
    renderWithQuery(<OpenTickets adminKey="k" guard={guard} />)

    expect(
      await screen.findByRole('row', { name: /#9 A person please Asked for a person/ }),
    ).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Load more' }))

    expect(await screen.findByRole('row', { name: /#4 Broken item/ })).toBeInTheDocument()
    expect(screen.getByRole('row', { name: /#9/ })).toBeInTheDocument() // page 1 kept
    expect(String(fetchMock.mock.calls[1][0])).toContain('cursor=9')
    expect(screen.queryByRole('button', { name: 'Load more' })).not.toBeInTheDocument()
  })

  it('shows an empty state', async () => {
    fetchMock.mockResolvedValue(Response.json({ items: [], next_cursor: null }))
    renderWithQuery(<OpenTickets adminKey="k" guard={guard} />)

    expect(await screen.findByText('No open tickets.')).toBeInTheDocument()
  })

  it('shows an error when the response has the wrong shape', async () => {
    fetchMock.mockResolvedValue(Response.json({ items: [{ id: 'x' }], next_cursor: null }))
    renderWithQuery(<OpenTickets adminKey="k" guard={guard} />)

    expect(await screen.findByRole('alert')).toHaveTextContent('Unexpected response')
  })
})

describe('RecentConversations', () => {
  it('lists chats with preview, message count and linked tickets', async () => {
    const chat: ConversationSummary = {
      id: 'f8d9e46c-3496-436b-a405-c64aa7583cbd',
      started_at: '2026-12-07T10:00:00Z',
      last_message_at: '2026-12-07T10:05:00Z',
      message_count: 8,
      preview: 'How long does a bKash refund take?',
      ticket_ids: [28],
    }
    fetchMock.mockResolvedValue(Response.json({ items: [chat], next_cursor: null }))
    renderWithQuery(<RecentConversations adminKey="k" guard={guard} />)

    const row = await screen.findByRole('row', { name: /bKash refund/ })
    expect(within(row).getByText('8')).toBeInTheDocument()
    expect(within(row).getByText('#28')).toBeInTheDocument()
    expect(within(row).getByText('f8d9e46c')).toBeInTheDocument()
  })
})
