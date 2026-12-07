import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useRef, useState, type FormEvent } from 'react'

import { MAX_UPLOAD_BYTES, uploadDocument, type UploadResult } from '@/api/admin'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'

interface UploadFormProps {
  adminKey: string
  guard: <T>(request: Promise<T>) => Promise<T> // signs out on 401
}

export function UploadForm({ adminKey, guard }: UploadFormProps) {
  const queryClient = useQueryClient()
  const inputRef = useRef<HTMLInputElement>(null)
  const [file, setFile] = useState<File | null>(null)
  const [tooLarge, setTooLarge] = useState(false)

  const upload = useMutation({
    mutationFn: (selected: File) => guard(uploadDocument(adminKey, selected)),
    onSuccess: () => {
      // The list on screen is now stale: mark it so and let Query refetch it.
      void queryClient.invalidateQueries({ queryKey: ['documents'] })
      setFile(null)
      if (inputRef.current) inputRef.current.value = ''
    },
  })

  function choose(selected: File | null) {
    upload.reset()
    setFile(selected)
    // Checked here too so a 6 MB file is not sent just to be rejected; the server decides.
    setTooLarge(selected !== null && selected.size > MAX_UPLOAD_BYTES)
  }

  function submit(event: FormEvent) {
    event.preventDefault()
    if (file && !tooLarge) upload.mutate(file)
  }

  return (
    <form onSubmit={submit} className="flex flex-col gap-2 rounded-lg border p-4">
      <label htmlFor="policy-file" className="font-medium">
        Upload a policy or FAQ
      </label>
      <p id="policy-file-hint" className="text-muted-foreground text-sm">
        PDF, TXT or Markdown, up to 5 MB. The same file uploaded twice is stored once.
      </p>
      <div className="flex flex-col gap-2 sm:flex-row">
        <Input
          id="policy-file"
          ref={inputRef}
          type="file"
          accept=".pdf,.txt,.md,application/pdf,text/plain,text/markdown"
          aria-describedby="policy-file-hint"
          onChange={(e) => choose(e.target.files?.[0] ?? null)}
        />
        <Button type="submit" disabled={!file || tooLarge || upload.isPending}>
          {upload.isPending ? 'Uploading…' : 'Upload'}
        </Button>
      </div>
      <Status
        tooLarge={tooLarge}
        pending={upload.isPending}
        error={upload.error}
        result={upload.data}
      />
    </form>
  )
}

interface StatusProps {
  tooLarge: boolean
  pending: boolean
  error: Error | null
  result: UploadResult | undefined
}

function Status({ tooLarge, pending, error, result }: StatusProps) {
  if (tooLarge) {
    return (
      <p role="alert" className="text-destructive text-sm">
        This file is larger than 5 MB.
      </p>
    )
  }
  if (error) {
    return (
      <p role="alert" className="text-destructive text-sm">
        {error.message}
      </p>
    )
  }
  return (
    <p role="status" className="text-muted-foreground min-h-5 text-sm">
      {/* Honest progress: the slow part (chunking + embeddings) happens on the server. */}
      {pending && 'Uploading and indexing… this can take a few seconds.'}
      {!pending &&
        result &&
        (result.created
          ? `Added ${result.document.name} (${result.document.chunk_count} chunks).`
          : `${result.document.name} was already uploaded; nothing changed.`)}
    </p>
  )
}
