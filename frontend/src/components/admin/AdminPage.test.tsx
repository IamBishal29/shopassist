import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'

import { MAX_UPLOAD_BYTES, type DocumentInfo } from '@/api/admin'

import { AdminPage } from './AdminPage'

const KEY = 'secret-key'
const doc = (id: number, name: string, chunks = 3): DocumentInfo => ({
  id,
  name,
  sha256: `sha${id}`,
  created_at: '2026-12-07T10:00:00Z',
  chunk_count: chunks,
})

/** A tiny fake server: GET lists, POST adds (or reports a duplicate); empty activity lists. */
function fakeServer(initial: DocumentInfo[] = [], uploadStatus = 201) {
  const documents = [...initial]
  return vi.fn<typeof fetch>(async (url, init) => {
    const headers = new Headers(init?.headers)
    if (headers.get('X-Admin-Key') !== KEY) {
      return Response.json({ detail: 'invalid or missing admin key' }, { status: 401 })
    }
    if (String(url).includes('/tickets') || String(url).includes('/conversations')) {
      return Response.json({ items: [], next_cursor: null })
    }
    if (init?.method !== 'POST') return Response.json(documents)
    if (uploadStatus >= 400) {
      return Response.json({ detail: 'unsupported file type .docx' }, { status: uploadStatus })
    }
    const file = (init.body as FormData).get('file') as File
    const added = doc(documents.length + 1, file.name)
    if (uploadStatus === 201) documents.push(added)
    return Response.json(
      { document: added, created: uploadStatus === 201 },
      { status: uploadStatus },
    )
  })
}

function renderAdmin() {
  const client = new QueryClient({ defaultOptions: { mutations: { retry: false } } })
  return render(
    <QueryClientProvider client={client}>
      <AdminPage />
    </QueryClientProvider>,
  )
}

async function signIn(key = KEY) {
  await userEvent.type(screen.getByLabelText('Admin key'), key)
  await userEvent.click(screen.getByRole('button', { name: 'Continue' }))
}

beforeEach(() => sessionStorage.clear())
afterEach(() => vi.unstubAllGlobals())

describe('AdminPage', () => {
  it('keeps the key in session storage and sends it as X-Admin-Key', async () => {
    const server = fakeServer([doc(1, 'shipping-and-delivery.md', 7)])
    vi.stubGlobal('fetch', server)
    renderAdmin()

    await signIn()

    const row = await screen.findByRole('row', { name: /shipping-and-delivery\.md/ })
    expect(within(row).getByText('7')).toBeInTheDocument()
    expect(sessionStorage.getItem('shopassist.adminKey')).toBe(KEY)
    expect(new Headers(server.mock.calls[0][1]?.headers).get('X-Admin-Key')).toBe(KEY)
  })

  it('forgets a rejected key and asks again', async () => {
    vi.stubGlobal('fetch', fakeServer())
    renderAdmin()

    await signIn('wrong')

    expect(await screen.findByRole('alert')).toHaveTextContent('not accepted')
    expect(screen.getByLabelText('Admin key')).toBeInTheDocument()
    expect(sessionStorage.getItem('shopassist.adminKey')).toBeNull()
  })

  it('uploads a file and refreshes the list', async () => {
    const server = fakeServer()
    vi.stubGlobal('fetch', server)
    renderAdmin()
    await signIn()
    expect(await screen.findByText(/No documents yet/)).toBeInTheDocument()

    await userEvent.upload(
      screen.getByLabelText('Upload a policy or FAQ'),
      new File(['Refunds take 5 days.'], 'refunds.md', { type: 'text/markdown' }),
    )
    await userEvent.click(screen.getByRole('button', { name: 'Upload' }))

    expect(await screen.findByRole('row', { name: /refunds\.md/ })).toBeInTheDocument()
    expect(screen.getByRole('status')).toHaveTextContent('Added refunds.md (3 chunks).')
    const post = server.mock.calls.find(([, init]) => init?.method === 'POST')?.[1]
    expect(new Headers(post?.headers).has('Content-Type')).toBe(false) // browser sets boundary
  })

  it('reports a duplicate upload as "nothing changed"', async () => {
    vi.stubGlobal('fetch', fakeServer([], 200))
    renderAdmin()
    await signIn()

    await userEvent.upload(screen.getByLabelText('Upload a policy or FAQ'), new File(['x'], 'a.md'))
    await userEvent.click(screen.getByRole('button', { name: 'Upload' }))

    expect(
      await screen.findByText('a.md was already uploaded; nothing changed.'),
    ).toBeInTheDocument()
  })

  it('shows the server reason when a file is rejected', async () => {
    vi.stubGlobal('fetch', fakeServer([], 422))
    renderAdmin()
    await signIn()

    await userEvent.upload(screen.getByLabelText('Upload a policy or FAQ'), new File(['x'], 'a.md'))
    await userEvent.click(screen.getByRole('button', { name: 'Upload' }))

    expect(await screen.findByRole('alert')).toHaveTextContent(
      'The file was rejected: unsupported file type .docx.',
    )
  })

  it('blocks a file over 5 MB before sending it', async () => {
    const server = fakeServer()
    vi.stubGlobal('fetch', server)
    renderAdmin()
    await signIn()

    await userEvent.upload(
      screen.getByLabelText('Upload a policy or FAQ'),
      new File([new Uint8Array(MAX_UPLOAD_BYTES + 1)], 'huge.pdf'),
    )

    expect(screen.getByRole('alert')).toHaveTextContent('larger than 5 MB')
    expect(screen.getByRole('button', { name: 'Upload' })).toBeDisabled()
    expect(server.mock.calls.every(([, init]) => init?.method !== 'POST')).toBe(true)
  })
})
