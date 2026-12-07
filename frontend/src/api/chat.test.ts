import { toChatEvent } from './chat'

describe('toChatEvent', () => {
  it('maps known events to typed values', () => {
    expect(toChatEvent({ event: 'token', data: '{"text":"Hi "}' })).toEqual({
      type: 'token',
      text: 'Hi ',
    })
    expect(toChatEvent({ event: 'handoff', data: '{"ticket_id":7}' })).toEqual({
      type: 'handoff',
      ticketId: 7,
    })
  })

  it.each([
    ['token', 'not json'],
    ['token', '{"text":42}'],
    ['done', '{"conversation_id":"c","kind":"hacked","refused":false,"tools_used":[]}'],
    ['citation', '{"number":1}'],
    ['surprise', '{}'],
    ['token', '["Hi"]'],
  ])('skips a malformed or unknown %s event', (event, data) => {
    expect(toChatEvent({ event, data })).toBeNull()
  })
})
