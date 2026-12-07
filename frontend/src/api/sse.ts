export interface RawSseEvent {
  event: string
  data: string
}

/**
 * Turn an SSE byte stream into events. Network chunks can end anywhere (even inside a
 * multi-byte character), so text is buffered and an event is emitted only when its
 * terminating blank line has arrived.
 */
export async function* readSseEvents(
  body: ReadableStream<Uint8Array>,
): AsyncGenerator<RawSseEvent> {
  const reader = body.getReader()
  const decoder = new TextDecoder() // { stream: true } keeps a split character for later
  let buffer = ''
  try {
    for (;;) {
      const { value, done } = await reader.read()
      if (done) break
      // Find boundaries on the raw text: normalising per chunk would turn a "\r\n" split
      // across two chunks into "\n\n", a false event boundary.
      buffer += decoder.decode(value, { stream: true })
      let match: RegExpExecArray | null
      while ((match = EVENT_END.exec(buffer)) !== null) {
        const event = parseBlock(buffer.slice(0, match.index))
        buffer = buffer.slice(match.index + match[0].length)
        if (event) yield event
      }
    }
  } finally {
    reader.releaseLock()
  }
}

const EVENT_END = /\r\n\r\n|\n\n|\r\r/ // a blank line, in any of the three line endings

function parseBlock(block: string): RawSseEvent | null {
  let event = 'message'
  const data: string[] = []
  for (const line of block.split(/\r\n|\r|\n/)) {
    if (line === '' || line.startsWith(':')) continue // comment / keep-alive
    const colon = line.indexOf(':')
    const field = colon === -1 ? line : line.slice(0, colon)
    const value = colon === -1 ? '' : line.slice(colon + 1).replace(/^ /, '')
    if (field === 'event') event = value
    else if (field === 'data') data.push(value)
  }
  return data.length ? { event, data: data.join('\n') } : null
}
