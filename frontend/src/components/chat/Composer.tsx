import { SendHorizontal, Square } from 'lucide-react'
import type { FormEvent, KeyboardEvent, Ref } from 'react'

import { Button } from '@/components/ui/button'
import { Textarea } from '@/components/ui/textarea'

export const MAX_MESSAGE_CHARS = 1000 // same limit as the API

interface ComposerProps {
  value: string
  onChange: (value: string) => void
  onSend: () => void
  onStop: () => void
  streaming: boolean
  inputRef?: Ref<HTMLTextAreaElement>
}

export function Composer({ value, onChange, onSend, onStop, streaming, inputRef }: ComposerProps) {
  const canSend = value.trim() !== '' && !streaming

  function submit(event: FormEvent) {
    event.preventDefault()
    if (canSend) onSend()
  }

  function onKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    // Enter sends, Shift+Enter is a new line; never send mid-composition (IME input).
    if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) {
      submit(event)
    }
  }

  return (
    <form onSubmit={submit} className="flex items-end gap-2">
      <label htmlFor="chat-input" className="sr-only">
        Message
      </label>
      {/* Never disabled while streaming: a disabled field loses keyboard focus. */}
      <Textarea
        id="chat-input"
        ref={inputRef}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        onKeyDown={onKeyDown}
        maxLength={MAX_MESSAGE_CHARS}
        rows={1}
        placeholder="Ask about delivery, refunds or your order…"
        aria-describedby="chat-input-hint"
        className="max-h-40 min-h-11 resize-none"
      />
      <p id="chat-input-hint" className="sr-only">
        Press Enter to send, Shift+Enter for a new line.
      </p>
      {streaming ? (
        <Button type="button" variant="outline" size="icon-lg" onClick={onStop} aria-label="Stop">
          <Square aria-hidden="true" />
        </Button>
      ) : (
        <Button type="submit" size="icon-lg" disabled={!canSend} aria-label="Send">
          <SendHorizontal aria-hidden="true" />
        </Button>
      )}
    </form>
  )
}
