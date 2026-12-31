import { describe, expect, it } from 'vitest'
import { isValidOfficerId } from '@/lib/officer-id'

describe('isValidOfficerId', () => {
  it('accepts exactly eight ASCII letters and digits', () => {
    expect(isValidOfficerId('A1b2C3d4')).toBe(true)
  })

  it.each(['short12', 'longer123', 'ID-12345', 'ID 12345', 'ÄBC12345', 'ABCD123\n'])(
    'rejects invalid officer ID %j',
    (value) => {
      expect(isValidOfficerId(value)).toBe(false)
    },
  )
})
