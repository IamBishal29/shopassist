import { FileText, LifeBuoy } from 'lucide-react'

import type { Citation } from '@/api/types'
import { Badge } from '@/components/ui/badge'
import type { ChatMessage } from '@/hooks/useChatStream'
import { cn } from '@/lib/utils'

interface MessageBubbleProps {
  message: ChatMessage
  streaming: boolean // this is the reply currently being streamed
}

export function MessageBubble({ message, streaming }: MessageBubbleProps) {
  if (message.role === 'user') {
    return (
      <article className="bg-primary text-primary-foreground max-w-[85%] self-end rounded-2xl rounded-br-sm px-3.5 py-2">
        <span className="sr-only">You said: </span>
        <p className="break-words whitespace-pre-wrap">{message.text}</p>
      </article>
    )
  }

  const handoff = message.kind === 'handoff'
  const refusal = message.kind === 'refusal'
  return (
    <article
      aria-busy={streaming}
      className={cn(
        'max-w-[85%] self-start rounded-2xl rounded-bl-sm border px-3.5 py-2',
        handoff
          ? 'border-amber-300 bg-amber-50 text-amber-950'
          : refusal
            ? 'bg-background text-muted-foreground border-dashed'
            : 'bg-muted border-transparent',
      )}
    >
      <span className="sr-only">ShopAssist said: </span>
      {handoff && (
        <p className="mb-1 flex items-center gap-1.5 text-sm font-semibold">
          <LifeBuoy aria-hidden="true" className="size-4" />
          Passed to our support team
          {message.ticketId !== undefined && (
            <Badge className="bg-amber-200 text-amber-950">Ticket #{message.ticketId}</Badge>
          )}
        </p>
      )}
      {message.text ? (
        <p className="break-words whitespace-pre-wrap">{message.text}</p>
      ) : (
        <TypingIndicator />
      )}
      {message.citations.length > 0 && <Sources citations={message.citations} />}
    </article>
  )
}

function Sources({ citations }: { citations: Citation[] }) {
  return (
    <ul aria-label="Sources" className="mt-2 flex flex-wrap gap-1.5">
      {byDocument(citations).map(({ name, numbers }) => (
        <li key={numbers[0]}>
          <Badge variant="outline" className="bg-background" title={name}>
            <FileText aria-hidden="true" />
            <span className="font-semibold">[{numbers.join(', ')}]</span> {sourceLabel(name)}
          </Badge>
        </li>
      ))}
    </ul>
  )
}

/** One chip per document: two chunks of the same file read as "[1, 3] Shipping". */
function byDocument(citations: Citation[]): { name: string; numbers: number[] }[] {
  const groups = new Map<number, { name: string; numbers: number[] }>()
  for (const c of citations) {
    const group = groups.get(c.document_id) ?? { name: c.document_name, numbers: [] }
    group.numbers.push(c.number)
    groups.set(c.document_id, group)
  }
  return [...groups.values()]
}

/** "returns-and-refunds.md" -> "Returns and refunds": readable, still the real document. */
function sourceLabel(fileName: string): string {
  const base = fileName.replace(/\.[a-z0-9]+$/i, '').replace(/[-_]+/g, ' ')
  return base.charAt(0).toUpperCase() + base.slice(1)
}

function TypingIndicator() {
  return (
    <p className="text-muted-foreground flex items-center gap-1 py-1">
      <span className="sr-only">ShopAssist is typing</span>
      {[0, 150, 300].map((delay) => (
        <span
          key={delay}
          aria-hidden="true"
          className="size-1.5 animate-bounce rounded-full bg-current"
          style={{ animationDelay: `${delay}ms` }}
        />
      ))}
    </p>
  )
}
