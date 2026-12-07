import { streamOf } from '@/test/streams'

import { readSseEvents, type RawSseEvent } from './sse'

async function collect(stream: ReadableStream<Uint8Array>): Promise<RawSseEvent[]> {
  const events: RawSseEvent[] = []
  for await (const event of readSseEvents(stream)) events.push(event)
  return events
}

describe('readSseEvents', () => {
  it('reassembles events split across chunks', async () => {
    const events = await collect(
      streamOf('event: tok', 'en\ndata: {"text":', '"Hi "}\n', '\nevent: done\ndata: {}\n\n'),
    )

    expect(events).toEqual([
      { event: 'token', data: '{"text":"Hi "}' },
      { event: 'done', data: '{}' },
    ])
  })

  it('handles CRLF, comments, multi-line data and an unfinished tail', async () => {
    const events = await collect(
      streamOf(': ping\r\n\r\nevent: x\r\ndata: a\r\ndata: b\r\n\r\nevent: cut\ndata: lost'),
    )

    expect(events).toEqual([{ event: 'x', data: 'a\nb' }])
  })

  it('does not see a false boundary when CRLF is split between chunks', async () => {
    const events = await collect(streamOf('event: a\r', '\ndata: 1\r\n\r\n'))

    expect(events).toEqual([{ event: 'a', data: '1' }])
  })

  it('decodes a multi-byte character split between chunks', async () => {
    const bytes = new TextEncoder().encode('data: "৳"\n\n') // Bangla taka sign: 3 bytes
    const stream = new ReadableStream<Uint8Array>({
      start(controller) {
        controller.enqueue(bytes.slice(0, 8))
        controller.enqueue(bytes.slice(8))
        controller.close()
      },
    })

    expect(await collect(stream)).toEqual([{ event: 'message', data: '"৳"' }])
  })
})
