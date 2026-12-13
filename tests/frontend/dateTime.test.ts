import {describe, expect, it} from 'vitest'
import {formatVietnameseDateTime} from '../../frontend/src/dateTime'

describe('Vietnamese date and time display', () => {
  it('pads the date and includes seconds with a 24-hour clock', () => {
    expect(formatVietnameseDateTime(new Date(2026, 0, 2, 3, 4, 5))).toBe('02/01/2026, 03:04:05')
    expect(formatVietnameseDateTime(new Date(2026, 11, 31, 19, 4, 5))).toBe('31/12/2026, 19:04:05')
  })
  it('handles unavailable timestamps', () => {
    expect(formatVietnameseDateTime(new Date(NaN))).toBe('—')
  })
})
