import { describe, expect, it } from 'vitest'
import { calibrateRgb } from '@/lib/offline-calibration'

function testCardImage(): Uint8Array {
  const image = new Uint8Array(224 * 224 * 3)
  image.fill(180)
  const draw = (x: number, y: number, colour: [number, number, number], width: number, height: number) => {
    for (let row = y; row < y + height; row += 1) {
      for (let column = x; column < x + width; column += 1) {
        const offset = (row * 224 + column) * 3
        image[offset] = colour[0]
        image[offset + 1] = colour[1]
        image[offset + 2] = colour[2]
      }
    }
  }
  draw(10, 10, [30, 30, 30], 72, 30)
  const patches: [number, number, number][] = [
    [240, 240, 240],
    [128, 128, 128],
    [200, 40, 40],
    [40, 160, 70],
  ]
  patches.forEach((colour, index) => draw(13 + index * 17, 13, colour, 13, 24))
  return image
}

describe('offline reference-card calibration', () => {
  it('detects the supported four-swatch reference card and returns finite calibration data', () => {
    const result = calibrateRgb(testCardImage())

    expect(result.cardFound).toBe(true)
    expect(result.bbox).not.toBeNull()
    expect(Number.isFinite(result.deltaEAfter)).toBe(true)
    expect(result.correctedRgb).toHaveLength(224 * 224 * 3)
  })

  it('does not detect a uniform no-card image', () => {
    const result = calibrateRgb(new Uint8Array(224 * 224 * 3).fill(180))

    expect(result.cardFound).toBe(false)
    expect(result.exposure).toBe('unknown')
    expect(result.deltaEAfter).toBeNull()
  })
})
