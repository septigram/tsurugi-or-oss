import { describe, it, expect } from 'vitest'
import { formatMessageTime } from './datetime'

describe('formatMessageTime', () => {
  it('formats ISO timestamp in ja-JP style', () => {
    const formatted = formatMessageTime('2026-07-07T04:55:00.000Z')
    expect(formatted).toMatch(/2026/)
    expect(formatted).toMatch(/07/)
    expect(formatted).toMatch(/55/)
  })

  it('returns original string for invalid input', () => {
    expect(formatMessageTime('not-a-date')).toBe('not-a-date')
  })
})
