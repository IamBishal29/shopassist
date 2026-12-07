# 18: Pagination (offset vs. cursor) and protecting admin endpoints

**Analogy:** a busy noticeboard with new notes pinned at the top all the time.
**Offset** says "skip 20 notes, show the next 20". If 3 notes are pinned while you read,
page 2 now repeats 3 you saw. **Cursor** (keyset) says "show 20 notes older than #1834",
and new notes at the top never move your place.

```mermaid
sequenceDiagram
    participant UI as Admin UI (useInfiniteQuery)
    participant API as GET /admin/tickets
    participant DB as Postgres
    UI->>API: ?limit=20 (X-Admin-Key)
    API->>DB: WHERE status='open' ORDER BY id DESC LIMIT 21
    DB-->>API: 21 rows → 20 items + "there is more"
    API-->>UI: {items, next_cursor: 1815}
    UI->>API: "Load more" → ?limit=20&cursor=1815
    API->>DB: … AND id < 1815 ORDER BY id DESC LIMIT 21
```

## Why we did it this way

- **Keyset over offset (decided):** stable while new chats and tickets arrive, and the
  database jumps straight to `id < cursor` on the primary-key index instead of scanning
  and throwing away `OFFSET` rows. The trade-off is no "jump to page 7", which an admin
  feed doesn't need.
- **Fetch `limit + 1`:** the extra row tells us whether a next page exists, without a
  `COUNT(*)`.
- **Conversations page by their newest message id.** It is unique and increasing, so the
  cursor gives an exact order. A chat that gets a new message moves to the top and shows
  up there on refresh. That is expected for a "latest activity" list.
- **No N+1:** ticket ids for a whole page come from one `IN (...)` query, not one query
  per row. The preview is a correlated subquery, written with an **alias**, because
  SQLAlchemy otherwise correlates both tables and the subquery loses its `FROM`.
- **Protecting admin endpoints:** `require_admin` sits on the whole `/admin` router, so
  new routes are covered by default and nobody has to remember it. The key is compared
  in constant time. `limit` is capped at 100 (no bulk dumps), responses are Pydantic
  models (never ORM objects), and text is already redacted at write time.
- **Frontend:** `useInfiniteQuery` keeps every loaded page and asks `getNextPageParam` for
  the next cursor. One `PagedSection` handles loading, error, empty and "Load more" for
  both tables. Less important columns are hidden on phones.

## Interview questions

1. **Offset vs. cursor pagination?** Offset is simple and allows random page access, but
   it drifts when rows are added and gets slower deep in the list. Cursor is stable and
   index-friendly, but only allows next/previous, and needs a unique, ordered key
   (add an id tiebreaker if you sort by a timestamp).
2. **How do you protect admin endpoints?** Use auth applied at the router level (secure by
   default), constant-time secret comparison, least data (redacted fields, DTOs),
   capped page sizes, and in production also rate limits and audit logs.
3. **What is the N+1 problem and how did you avoid it here?** It is one query for the list
   plus one per row for related data. Batch it: one `IN` query per page (or a join),
   just as you would use `Include` or a projection instead of lazy loading in EF Core.
