# 17: Server state with TanStack Query, and where an admin key lives

**Analogy:** a shop's stock board. The real stock is in the warehouse (server). The board
in the shop (browser cache) is a copy that can go stale. TanStack Query is the clerk:
it reads the board from the warehouse, remembers it, and when a delivery arrives
(**mutation**) it crosses the board out (**invalidates** it) and reads it again.

```mermaid
sequenceDiagram
    participant U as Admin
    participant Q as TanStack Query cache
    participant API as /api/admin/documents
    U->>Q: enter key (sessionStorage)
    Q->>API: GET (X-Admin-Key) — useQuery(['documents', key])
    API-->>Q: list → table
    U->>API: POST multipart — useMutation(upload)
    API-->>U: 201 Added / 200 already uploaded / 413 / 422 / 401
    U->>Q: onSuccess: invalidateQueries(['documents'])
    Q->>API: GET again → table updates
```

## Why we did it this way

- **Query over useEffect + fetch:** caching, loading/error states, retries, de-duplicated
  requests and refetch-on-focus come built in. Every hand-written `useEffect` fetch
  ends up re-implementing these, usually with race conditions.
- **Invalidate, don't patch:** after an upload we mark the list stale and refetch. The
  server stays the source of truth, including chunk counts we can't know in the browser.
- **Retry only what can succeed:** 4xx (wrong key, bad file) never retries, and 5xx
  retries once. A 401 clears the stored key and asks again.
- **The key is part of the cache key** (`['documents', key]`), so a different key never
  sees another key's cached list.
- **Admin key in sessionStorage:** it disappears when the tab closes, isn't shared
  across tabs, and isn't sent automatically (a cookie would be, which opens CSRF).
  Any script on the page can still read it, so the real defence is no XSS (React escapes
  text and we never render raw HTML). Fine for the PRD's "simple admin key". A real
  product would use proper login with httpOnly session cookies.
- **Uploads:** `FormData` without a manual `Content-Type`, because the browser adds the
  multipart boundary. A client-side size check gives instant feedback, and the server
  still enforces the limit. The progress shown is honest: the slow part is
  server-side embedding, so we show "Uploading and indexing…" instead of a fake
  percentage bar.
- **No router library** (decided): two pages, one `pathname` check.
- **Screenshot review caught a mobile bug:** the header wrapped and the table scrolled
  sideways at 375 px. Both are fixed before the PR.

## Interview questions

1. **What does TanStack Query give you over useEffect + fetch?** A cache keyed by query
   key, status flags, retries with backoff, request de-duplication, background
   refetch, and invalidation after mutations. It also avoids the race conditions and
   stale closures that hand-written effects tend to have.
2. **Where should an admin key live in the browser?** Ideally nowhere: use an httpOnly,
   SameSite session cookie from a real login. For a simple shared key, prefer
   sessionStorage over localStorage, and remember that any storage is readable by XSS.
3. **How do you show upload progress honestly?** Byte progress needs XHR or streams and
   only covers the transfer. When server processing dominates, show a pending state
   and the result (created vs. duplicate) instead.
