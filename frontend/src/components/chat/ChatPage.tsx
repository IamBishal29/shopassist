import { useEffect, useRef, useState } from 'react'

import { useChatStream } from '@/hooks/useChatStream'

import { Composer } from './Composer'
import { MessageBubble } from './MessageBubble'

const EXAMPLES = [
  'How long does a bKash refund take?',
  'Where is my order 1035?',
  'Do you deliver outside Dhaka?',
]

export function ChatPage() {
  const { messages, status, error, send, abort } = useChatStream()
  const [draft, setDraft] = useState('')
  const inputRef = useRef<HTMLTextAreaElement>(null)
  const endRef = useRef<HTMLDivElement>(null)
  const streaming = status === 'streaming'

  // Keep the newest message in view (scrollIntoView is missing in jsdom, hence ?.).
  useEffect(() => {
    endRef.current?.scrollIntoView?.({ behavior: 'smooth', block: 'end' })
  }, [messages])

  // When a reply ends, give focus back to the input so keyboard users can continue.
  useEffect(() => {
    if (status !== 'streaming' && messages.length > 0) inputRef.current?.focus()
  }, [status, messages.length])

  function submit(text: string) {
    void send(text)
    setDraft('') // optimistic: the message already shows in the list
    inputRef.current?.focus()
  }

  const lastId = messages.at(-1)?.id

  return (
    <div className="mx-auto flex h-dvh max-w-2xl flex-col">
      <header className="border-b px-4 py-3">
        <h1 className="text-lg font-semibold">ShopAssist</h1>
        <p className="text-muted-foreground text-sm">
          Answers from our shop policies and your order status.
        </p>
      </header>

      <main
        role="log"
        aria-live="polite"
        aria-label="Conversation"
        className="flex flex-1 flex-col gap-3 overflow-y-auto px-4 py-4"
      >
        {messages.length === 0 ? (
          <section aria-labelledby="examples-heading" className="m-auto text-center">
            <h2 id="examples-heading" className="mb-3 font-medium">
              How can we help?
            </h2>
            <ul className="flex flex-col gap-2">
              {EXAMPLES.map((example) => (
                <li key={example}>
                  <button
                    type="button"
                    onClick={() => submit(example)}
                    className="hover:bg-muted focus-visible:ring-ring/50 w-full rounded-lg border px-3 py-2 text-sm outline-none focus-visible:ring-3"
                  >
                    {example}
                  </button>
                </li>
              ))}
            </ul>
          </section>
        ) : (
          messages.map((m) => (
            <MessageBubble key={m.id} message={m} streaming={streaming && m.id === lastId} />
          ))
        )}
        <div ref={endRef} />
      </main>

      <footer className="border-t px-4 pt-3 pb-[max(0.75rem,env(safe-area-inset-bottom))]">
        {error && (
          <p role="alert" className="text-destructive mb-2 text-sm">
            {error}
          </p>
        )}
        <Composer
          value={draft}
          onChange={setDraft}
          onSend={() => submit(draft)}
          onStop={abort}
          streaming={streaming}
          inputRef={inputRef}
        />
      </footer>
    </div>
  )
}
