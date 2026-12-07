import { useInfiniteQuery } from '@tanstack/react-query'

import {
  listConversations,
  listTickets,
  shouldRetry,
  type ConversationSummary,
  type Ticket,
  type TicketReason,
} from '@/api/admin'
import {
  Table,
  TableBody,
  TableCaption,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { formatDateTime } from '@/lib/format'

import { PagedSection } from './PagedSection'

interface ActivityProps {
  adminKey: string
  guard: <T>(request: Promise<T>) => Promise<T>
}

const REASON_LABELS: Record<TicketReason, string> = {
  user_request: 'Asked for a person',
  no_answer: 'No answer found',
  ungrounded: 'Unsupported answer blocked',
  max_steps: 'Too many steps',
}

const shortId = (id: string) => id.slice(0, 8)

export function OpenTickets({ adminKey, guard }: ActivityProps) {
  const query = useInfiniteQuery({
    queryKey: ['tickets', 'open', adminKey],
    queryFn: ({ pageParam }) => guard(listTickets(adminKey, pageParam)),
    initialPageParam: undefined as number | undefined,
    getNextPageParam: (last) => last.next_cursor ?? undefined, // null = no more pages
    retry: shouldRetry,
  })
  return (
    <PagedSection
      id="tickets-heading"
      title="Open hand-off tickets"
      empty="No open tickets."
      query={query}
    >
      {(tickets: Ticket[]) => (
        <Table>
          <TableCaption className="sr-only">Open hand-off tickets, newest first</TableCaption>
          <TableHeader>
            <TableRow>
              <TableHead>Ticket</TableHead>
              <TableHead>Question</TableHead>
              <TableHead>Reason</TableHead>
              <TableHead className="hidden sm:table-cell">Created</TableHead>
              <TableHead className="hidden sm:table-cell">Chat</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {tickets.map((t) => (
              <TableRow key={t.id}>
                <TableCell className="font-medium tabular-nums">#{t.id}</TableCell>
                <TableCell className="max-w-40 truncate sm:max-w-64" title={t.question}>
                  {t.question}
                </TableCell>
                <TableCell className="whitespace-normal">{REASON_LABELS[t.reason]}</TableCell>
                <TableCell className="hidden sm:table-cell">
                  {formatDateTime(t.created_at)}
                </TableCell>
                <TableCell className="text-muted-foreground hidden font-mono text-xs sm:table-cell">
                  {t.conversation_id ? shortId(t.conversation_id) : '—'}
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      )}
    </PagedSection>
  )
}

export function RecentConversations({ adminKey, guard }: ActivityProps) {
  const query = useInfiniteQuery({
    queryKey: ['conversations', adminKey],
    queryFn: ({ pageParam }) => guard(listConversations(adminKey, pageParam)),
    initialPageParam: undefined as number | undefined,
    getNextPageParam: (last) => last.next_cursor ?? undefined,
    retry: shouldRetry,
  })
  return (
    <PagedSection
      id="conversations-heading"
      title="Recent conversations"
      empty="No conversations yet."
      query={query}
    >
      {(conversations: ConversationSummary[]) => (
        <Table>
          <TableCaption className="sr-only">
            Recent conversations, latest activity first
          </TableCaption>
          <TableHeader>
            <TableRow>
              <TableHead>First question</TableHead>
              <TableHead className="text-right">Messages</TableHead>
              <TableHead className="hidden sm:table-cell">Last activity</TableHead>
              <TableHead>Tickets</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {conversations.map((c) => (
              <TableRow key={c.id}>
                <TableCell className="max-w-40 truncate sm:max-w-72" title={c.preview}>
                  {c.preview || '—'}
                  <span className="text-muted-foreground block font-mono text-xs">
                    {shortId(c.id)}
                  </span>
                </TableCell>
                <TableCell className="text-right tabular-nums">{c.message_count}</TableCell>
                <TableCell className="hidden sm:table-cell">
                  {formatDateTime(c.last_message_at)}
                </TableCell>
                <TableCell className="tabular-nums">
                  {c.ticket_ids.length ? c.ticket_ids.map((id) => `#${id}`).join(', ') : '—'}
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      )}
    </PagedSection>
  )
}
