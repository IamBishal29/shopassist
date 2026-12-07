import { useState, type FormEvent } from 'react'

import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'

interface KeyFormProps {
  rejected: boolean
  onSubmit: (key: string) => void
}

export function KeyForm({ rejected, onSubmit }: KeyFormProps) {
  const [value, setValue] = useState('')

  function submit(event: FormEvent) {
    event.preventDefault()
    if (value.trim()) onSubmit(value.trim())
  }

  return (
    <form onSubmit={submit} className="mx-auto flex max-w-sm flex-col gap-3 pt-16">
      <h2 className="text-lg font-semibold">Admin sign-in</h2>
      <label htmlFor="admin-key" className="text-sm font-medium">
        Admin key
      </label>
      <Input
        id="admin-key"
        type="password"
        autoComplete="off"
        value={value}
        onChange={(e) => setValue(e.target.value)}
        aria-invalid={rejected}
        aria-describedby={rejected ? 'admin-key-error' : undefined}
      />
      {rejected && (
        <p id="admin-key-error" role="alert" className="text-destructive text-sm">
          That admin key was not accepted. Please check it and try again.
        </p>
      )}
      <p className="text-muted-foreground text-xs">
        Kept in this tab only (session storage) and cleared when you close it.
      </p>
      <Button type="submit" disabled={!value.trim()}>
        Continue
      </Button>
    </form>
  )
}
