import type { InfiniteData, UseInfiniteQueryResult } from '@tanstack/react-query'
import type { ReactNode } from 'react'

import type { Page } from '@/api/admin'
import { Button } from '@/components/ui/button'

interface PagedSectionProps<T> {
  id: string
  title: string
  empty: string
  query: UseInfiniteQueryResult<InfiniteData<Page<T>>, Error>
  children: (items: T[]) => ReactNode
}

/** Loading, error, empty and "Load more" for any keyset-paged admin list. */
export function PagedSection<T>({ id, title, empty, query, children }: PagedSectionProps<T>) {
  const items = query.data?.pages.flatMap((page) => page.items) ?? []
  return (
    <section aria-labelledby={id} className="flex flex-col gap-2">
      <h2 id={id} className="font-medium">
        {title}
      </h2>
      {query.isPending ? (
        <p role="status" className="text-muted-foreground text-sm">
          Loading…
        </p>
      ) : query.isError && items.length === 0 ? (
        <p role="alert" className="text-destructive text-sm">
          {query.error.message}
        </p>
      ) : items.length === 0 ? (
        <p className="text-muted-foreground text-sm">{empty}</p>
      ) : (
        <>
          {children(items)}
          {query.isFetchNextPageError && (
            <p role="alert" className="text-destructive text-sm">
              {query.error?.message}
            </p>
          )}
          {query.hasNextPage && (
            <Button
              variant="outline"
              size="sm"
              className="self-start"
              disabled={query.isFetchingNextPage}
              onClick={() => void query.fetchNextPage()}
            >
              {query.isFetchingNextPage ? 'Loading…' : 'Load more'}
            </Button>
          )}
        </>
      )}
    </section>
  )
}
