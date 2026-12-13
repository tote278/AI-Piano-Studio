import { describe, expect, it } from 'vitest'
import { isHealthy } from '../../frontend/src/api'

describe('service health', () => {
  it('accepts a successful health response', () =>
    expect(isHealthy({ status: 'ok' })).toBe(true))
  it('rejects an absent or unexpected status', () => {
    for (const value of [null, '', {}, { status: 'error' }])
      expect(isHealthy(value)).toBe(false)
  })
})
