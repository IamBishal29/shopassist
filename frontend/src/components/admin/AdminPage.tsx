import { useQuery } from '@tanstack/react-query'
import { useCallback, useState } from 'react'

import { AdminApiError, listDocuments, shouldRetry } from '@/api/admin'
import { Button } from '@/components/ui/button'
import { useAdminKey } from '@/hooks/useAdminKey'

import { OpenTickets, RecentConversations } from './ActivityTables'
import { DocumentTable } from './DocumentTable'
import { KeyForm } from './KeyForm'
import { UploadForm } from './UploadForm'

export function AdminPage() {
  const { adminKey, save, clear } = useAdminKey()
  const [rejected, setRejected] = useState(false)

  // A 401 means the stored key is wrong: forget it and ask again (never keep retrying).
  const guard = useCallback(
    async <T,>(request: Promise<T>): Promise<T> => {
      try {
        return await request
      } catch (error) {
        if (error instanceof AdminApiError && error.status === 401) {
          clear()
          setRejected(true)
        }
        throw error
      }
    },
    [clear],
  )

  return (
    <div className="mx-auto flex min-h-dvh max-w-3xl flex-col px-4">
      <header className="flex items-center justify-between border-b py-3">
        <div>
          <h1 className="text-lg font-semibold">ShopAssist admin</h1>
          <p className="text-muted-foreground text-sm">
            Tickets, conversations and the policies the assistant answers from.
          </p>
        </div>
        <nav aria-label="Admin" className="flex items-center gap-2">
          <a href="/" className="text-sm whitespace-nowrap underline-offset-4 hover:underline">
            Chat
          </a>
          {adminKey && (
            <Button variant="outline" size="sm" onClick={clear}>
              Sign out
            </Button>
          )}
        </nav>
      </header>
      <main className="flex flex-col gap-6 py-6">
        {adminKey ? (
          <>
            {/* Most actionable first: tickets waiting for a human, then chats, then docs. */}
            <OpenTickets adminKey={adminKey} guard={guard} />
            <RecentConversations adminKey={adminKey} guard={guard} />
            <Documents adminKey={adminKey} guard={guard} />
          </>
        ) : (
          <KeyForm
            rejected={rejected}
            onSubmit={(key) => {
              setRejected(false)
              save(key)
            }}
          />
        )}
      </main>
    </div>
  )
}

interface DocumentsProps {
  adminKey: string
  guard: <T>(request: Promise<T>) => Promise<T>
}

function Documents({ adminKey, guard }: DocumentsProps) {
  const documents = useQuery({
    // The key is part of the cache key: another key never sees this key's cached list.
    queryKey: ['documents', adminKey],
    queryFn: () => guard(listDocuments(adminKey)),
    retry: shouldRetry,
  })

  return (
    <>
      <UploadForm adminKey={adminKey} guard={guard} />
      <section aria-labelledby="documents-heading" className="flex flex-col gap-2">
        <h2 id="documents-heading" className="font-medium">
          Documents
        </h2>
        <DocumentTable
          documents={documents.data}
          loading={documents.isPending}
          error={documents.error}
        />
      </section>
    </>
  )
}
