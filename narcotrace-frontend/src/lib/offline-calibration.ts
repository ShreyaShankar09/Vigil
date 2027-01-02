const CANON = 224
const CELL_W = 13
const CELL_H = 24
const PITCH = 17
const INSET_X = 3
const INSET_Y = 3
const CARD_W = 72
const CARD_H = 30
const SCALES = [0.7, 0.8, 0.9, 1, 1.1, 1.2, 1.3, 1.4]
const TRUE_RGB: Record<string, [number, number, number]> = {
  frame: [30, 30, 30],
  grey: [128, 128, 128],
  white: [240, 240, 240],
  red: [200, 40, 40],
  green: [40, 160, 70],
  blue: [80, 130, 205],
  yellow: [225, 190, 35],
}

export interface OfflineCalibration {
  cardFound: boolean
  squaredRgb: Uint8Array
  correctedRgb: Uint8Array
  exposure: 'ok' | 'dim' | 'bright' | 'dark' | 'clipped' | 'unknown'
  cast: 'warm' | 'neutral' | 'cool' | 'unknown'
  cctK: number | null
  deltaEBefore: number | null
  deltaEAfter: number | null
  bbox: [number, number, number, number] | null
}

interface IntegralImages {
  sums: [Float64Array, Float64Array, Float64Array]
  squares: [Float64Array, Float64Array, Float64Array]
  stride: number
}

interface PatchStats {
  mean: [number, number, number]
  maxStd: number
}

interface CardHit {
  score: number
  x: number
  y: number
  rotation: number
  cw: number
  ch: number
  pitch: number
  insetX: number
  insetY: number
  gapW: number
  cardW: number
  cardH: number
  reverse: boolean
}

function integralImages(rgb: Uint8Array): IntegralImages {
  const stride = CANON + 1
  const sums: [Float64Array, Float64Array, Float64Array] = [
    new Float64Array(stride * stride),
    new Float64Array(stride * stride),
    new Float64Array(stride * stride),
  ]
  const squares: [Float64Array, Float64Array, Float64Array] = [
    new Float64Array(stride * stride),
    new Float64Array(stride * stride),
    new Float64Array(stride * stride),
  ]
  for (let y = 0; y < CANON; y += 1) {
    const rowSum = [0, 0, 0]
    const rowSquare = [0, 0, 0]
    for (let x = 0; x < CANON; x += 1) {
      const source = (y * CANON + x) * 3
      const target = (y + 1) * stride + x + 1
      const above = y * stride + x + 1
      for (let channel = 0; channel < 3; channel += 1) {
        const value = rgb[source + channel]
        rowSum[channel] += value
        rowSquare[channel] += value * value
        sums[channel][target] = sums[channel][above] + rowSum[channel]
        squares[channel][target] = squares[channel][above] + rowSquare[channel]
      }
    }
  }
  return { sums, squares, stride }
}

function rectSum(integral: Float64Array, stride: number, x: number, y: number, w: number, h: number): number {
  const right = x + w
  const bottom = y + h
  return integral[bottom * stride + right]
    - integral[y * stride + right]
    - integral[bottom * stride + x]
    + integral[y * stride + x]
}

function patchStats(
  integral: IntegralImages,
  x: number,
  y: number,
  w: number,
  h: number,
): PatchStats {
  const count = w * h
  const mean = [0, 0, 0] as [number, number, number]
  let maxStd = 0
  for (let channel = 0; channel < 3; channel += 1) {
    const total = rectSum(integral.sums[channel], integral.stride, x, y, w, h)
    const totalSquare = rectSum(integral.squares[channel], integral.stride, x, y, w, h)
    mean[channel] = total / count
    maxStd = Math.max(maxStd, Math.sqrt(Math.max(0, totalSquare / count - mean[channel] ** 2)))
  }
  return { mean, maxStd }
}

function rotateRgb(rgb: Uint8Array, rotation: number): Uint8Array {
  if (rotation === 0) return rgb
  const rotated = new Uint8Array(rgb.length)
  for (let y = 0; y < CANON; y += 1) {
    for (let x = 0; x < CANON; x += 1) {
      let targetX = x
      let targetY = y
      if (rotation === 1) {
        targetX = y
        targetY = CANON - 1 - x
      } else if (rotation === 2) {
        targetX = CANON - 1 - x
        targetY = CANON - 1 - y
      } else {
        targetX = CANON - 1 - y
        targetY = x
      }
      const from = (y * CANON + x) * 3
      const to = (targetY * CANON + targetX) * 3
      rotated[to] = rgb[from]
      rotated[to + 1] = rgb[from + 1]
      rotated[to + 2] = rgb[from + 2]
    }
  }
  return rotated
}

function luminance(rgb: [number, number, number]): number {
  return 0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2]
}

function searchCard(rgb: Uint8Array, rotation: number): CardHit | null {
  const integral = integralImages(rgb)
  let best: CardHit | null = null
  for (const scale of SCALES) {
    const cw = Math.max(3, Math.round(CELL_W * scale))
    const ch = Math.max(3, Math.round(CELL_H * scale))
    const pitch = Math.round(PITCH * scale)
    const insetX = Math.round(INSET_X * scale)
    const insetY = Math.round(INSET_Y * scale)
    const cardW = Math.round(CARD_W * scale)
    const cardH = Math.round(CARD_H * scale)
    if (cardW >= CANON || cardH >= CANON) continue
    const gapW = Math.max(2, pitch - cw)
    const cellX = Array.from({ length: 4 }, (_, index) => insetX + index * pitch)
    const maxX = CANON - cardW
    const maxY = CANON - cardH

    for (let y = 0; y <= maxY; y += 1) {
      for (let x = 0; x <= maxX; x += 1) {
        const cells = cellX.map((offset) => patchStats(integral, x + offset, y + insetY, cw, ch))
        const gaps = [0, 1, 2].map((index) =>
          patchStats(integral, x + insetX + index * pitch + cw, y + insetY, gapW, ch),
        )
        for (const reverse of [false, true]) {
          const order = reverse ? [3, 2, 1, 0] : [0, 1, 2, 3]
          const white = cells[order[0]].mean
          const grey = cells[order[1]].mean
          const red = cells[order[2]].mean
          const green = cells[order[3]].mean
          const frameLum = gaps.reduce((sum, item) => sum + luminance(item.mean), 0) / gaps.length
          const whiteLum = luminance(white)
          const greyLum = luminance(grey)
          let valid = whiteLum / (greyLum + 1) > 1.3
            && whiteLum / (greyLum + 1) < 2.8
            && greyLum / (frameLum + 1) > 1.7
            && red[0] > 1.5 * Math.max(red[1], red[2])
            && green[1] > 1.2 * Math.max(green[0], green[2])
            && whiteLum < 252
          for (const cell of cells) {
            valid &&= cell.maxStd < 0.4 * (cell.mean.reduce((sum, value) => sum + value, 0) / 3 + 12)
          }
          if (!valid) continue
          const score = -Math.abs(Math.log((whiteLum + 1) / (greyLum + 1) / 1.875))
            - 0.5 * Math.abs(Math.log((greyLum + 1) / (frameLum + 1) / 4.2))
            - cells.reduce((sum, cell) => sum + cell.maxStd / 60, 0)
          if (best === null || score > best.score) {
            best = {
              score, x, y, rotation, cw, ch, pitch, insetX, insetY, gapW,
              cardW, cardH, reverse,
            }
          }
        }
      }
    }
  }
  return best
}

function medianPatch(
  rgb: Uint8Array,
  x: number,
  y: number,
  w: number,
  h: number,
): [number, number, number] {
  const channels: [number[], number[], number[]] = [[], [], []]
  for (let row = y; row < y + h; row += 1) {
    for (let column = x; column < x + w; column += 1) {
      const offset = (row * CANON + column) * 3
      channels[0].push(rgb[offset])
      channels[1].push(rgb[offset + 1])
      channels[2].push(rgb[offset + 2])
    }
  }
  return channels.map((values) => {
    values.sort((left, right) => left - right)
    const middle = Math.floor(values.length / 2)
    return values.length % 2 === 0
      ? (values[middle - 1] + values[middle]) / 2
      : values[middle]
  }) as [number, number, number]
}

function interpolateCurve(observed: number[], truth: number[]): Uint8Array {
  const lut = new Uint8Array(256)
  const lowSlope = (truth[1] - truth[0]) / Math.max(observed[1] - observed[0], 1)
  const last = observed.length - 1
  const highSlope = (truth[last] - truth[last - 1]) / Math.max(observed[last] - observed[last - 1], 1)
  for (let value = 0; value < 256; value += 1) {
    let output: number
    if (value < observed[0]) {
      output = truth[0] + (value - observed[0]) * lowSlope
    } else if (value > observed[last]) {
      output = truth[last] + (value - observed[last]) * highSlope
    } else {
      let index = 0
      while (index < last - 1 && value > observed[index + 1]) index += 1
      const span = Math.max(observed[index + 1] - observed[index], 1)
      const fraction = (value - observed[index]) / span
      output = truth[index] + fraction * (truth[index + 1] - truth[index])
    }
    lut[value] = Math.round(Math.max(0, Math.min(255, output)))
  }
  return lut
}

function inverse3(matrix: number[][]): number[][] {
  const [[a, b, c], [d, e, f], [g, h, i]] = matrix
  const determinant = a * (e * i - f * h) - b * (d * i - f * g) + c * (d * h - e * g)
  if (Math.abs(determinant) < 1e-12) throw new Error('Calibration matrix is singular')
  const scale = 1 / determinant
  return [
    [(e * i - f * h) * scale, (c * h - b * i) * scale, (b * f - c * e) * scale],
    [(f * g - d * i) * scale, (a * i - c * g) * scale, (c * d - a * f) * scale],
    [(d * h - e * g) * scale, (b * g - a * h) * scale, (a * e - b * d) * scale],
  ]
}

function fitMatrix(names: string[], observed: Record<string, [number, number, number]>): number[][] {
  const lambda = 0.1
  const x = names.map((name) => observed[name].map((value) => value / 255))
  const truth = names.map((name) => TRUE_RGB[name].map((value) => value / 255))
  const covariance = Array.from({ length: 3 }, (_, row) =>
    Array.from({ length: 3 }, (_, column) =>
      x.reduce((sum, sample) => sum + sample[row] * sample[column], 0) + (row === column ? lambda : 0),
    ),
  )
  const mapped = Array.from({ length: 3 }, (_, row) =>
    Array.from({ length: 3 }, (_, column) =>
      truth.reduce((sum, sample, index) => sum + sample[row] * x[index][column], 0)
        + (row === column ? lambda : 0),
    ),
  )
  const inverse = inverse3(covariance)
  return mapped.map((row) =>
    Array.from({ length: 3 }, (_, column) =>
      row.reduce((sum, value, index) => sum + value * inverse[index][column], 0),
    ),
  )
}

function toneColour(colour: [number, number, number], luts: Uint8Array[]): [number, number, number] {
  return [0, 1, 2].map((channel) =>
    luts[channel][Math.max(0, Math.min(255, Math.round(colour[channel])))],
  ) as [number, number, number]
}

function applyMatrix(matrix: number[][], colour: [number, number, number]): [number, number, number] {
  return matrix.map((row) => row.reduce((sum, value, channel) =>
    sum + value * colour[channel] / 255, 0) * 255) as [number, number, number]
}

function lab(rgb: [number, number, number]): [number, number, number] {
  const linear = rgb.map((value) => {
    const channel = Math.max(0, Math.min(1, value / 255))
    return channel <= 0.04045 ? channel / 12.92 : ((channel + 0.055) / 1.055) ** 2.4
  })
  const x = (0.4124564 * linear[0] + 0.3575761 * linear[1] + 0.1804375 * linear[2]) / 0.95047
  const y = 0.2126729 * linear[0] + 0.7151522 * linear[1] + 0.072175 * linear[2]
  const z = (0.0193339 * linear[0] + 0.119192 * linear[1] + 0.9503041 * linear[2]) / 1.08883
  const pivot = (value: number) => value > 0.008856 ? Math.cbrt(value) : 7.787 * value + 16 / 116
  const fx = pivot(x)
  const fy = pivot(y)
  const fz = pivot(z)
  return [116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz)]
}

function deltaE(left: [number, number, number], right: [number, number, number]): number {
  const a = lab(left)
  const b = lab(right)
  return Math.sqrt(a.reduce((sum, value, index) => sum + (value - b[index]) ** 2, 0))
}

function cct(white: [number, number, number]): number | null {
  const linear = white.map((value) => {
    const channel = value / 255
    return channel <= 0.04045 ? channel / 12.92 : ((channel + 0.055) / 1.055) ** 2.4
  })
  const x = 0.4124 * linear[0] + 0.3576 * linear[1] + 0.1805 * linear[2]
  const y = 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]
  const z = 0.0193 * linear[0] + 0.1192 * linear[1] + 0.9505 * linear[2]
  const total = x + y + z
  if (total <= 0) return null
  const n = (x / total - 0.332) / (0.1858 - y / total)
  return 449 * n ** 3 + 3525 * n ** 2 + 6823.3 * n + 5520.33
}

function toOriginalBox(hit: CardHit): [number, number, number, number] {
  if (hit.rotation === 1) {
    return [CANON - (hit.y + hit.cardH), hit.x, hit.cardH, hit.cardW]
  }
  if (hit.rotation === 2) {
    return [CANON - (hit.x + hit.cardW), CANON - (hit.y + hit.cardH), hit.cardW, hit.cardH]
  }
  if (hit.rotation === 3) {
    return [hit.y, CANON - (hit.x + hit.cardW), hit.cardH, hit.cardW]
  }
  return [hit.x, hit.y, hit.cardW, hit.cardH]
}

export function calibrateRgb(squaredRgb: Uint8Array): OfflineCalibration {
  if (squaredRgb.length !== CANON * CANON * 3) throw new Error('Expected a 224x224 RGB image')
  let best: CardHit | null = null
  for (let rotation = 0; rotation < 4; rotation += 1) {
    const rotated = rotateRgb(squaredRgb, rotation)
    const candidate = searchCard(rotated, rotation)
    if (candidate && (best === null || candidate.score > best.score)) best = candidate
  }

  if (!best) {
    let brightness = 0
    for (let pixel = 0; pixel < squaredRgb.length; pixel += 3) {
      brightness += luminance([squaredRgb[pixel], squaredRgb[pixel + 1], squaredRgb[pixel + 2]])
    }
    brightness /= CANON * CANON
    const exposure = brightness < 45 ? 'dark' : brightness > 235 ? 'clipped' : 'unknown'
    return {
      cardFound: false,
      squaredRgb,
      correctedRgb: squaredRgb,
      exposure,
      cast: 'unknown',
      cctK: null,
      deltaEBefore: null,
      deltaEAfter: null,
      bbox: null,
    }
  }

  const rotated = rotateRgb(squaredRgb, best.rotation)
  const cellNames = best.reverse ? ['green', 'red', 'grey', 'white'] : ['white', 'grey', 'red', 'green']
  const observed: Record<string, [number, number, number]> = {}
  for (let index = 0; index < 4; index += 1) {
    observed[cellNames[index]] = medianPatch(
      rotated,
      best.x + best.insetX + index * best.pitch,
      best.y + best.insetY,
      best.cw,
      best.ch,
    )
  }
  const frame: [number, number, number] = [0, 1, 2].map((channel) =>
    [0, 1, 2].reduce((sum, index) => sum + medianPatch(
      rotated,
      best.x + best.insetX + index * best.pitch + best.cw,
      best.y + best.insetY,
      best.gapW,
      best.ch,
    )[channel], 0) / 3,
  ) as [number, number, number]
  observed.frame = frame

  const luts = [0, 1, 2].map((channel) => interpolateCurve(
    ['frame', 'grey', 'white'].map((name) => observed[name][channel]),
    ['frame', 'grey', 'white'].map((name) => TRUE_RGB[name][channel]),
  ))
  const sixPatch = best.x + best.insetX + 5 * best.pitch + best.cw <= CANON
    && best.y + best.insetY + best.ch <= CANON
  const extraX = best.x + best.insetX + 4 * best.pitch
  if (sixPatch) {
    const blue = medianPatch(rotated, extraX, best.y + best.insetY, best.cw, best.ch)
    const yellow = medianPatch(rotated, extraX + best.pitch, best.y + best.insetY, best.cw, best.ch)
    if (
      blue[2] > blue[0] * 1.3
      && blue[1] > blue[0] * 1.2
      && yellow[0] > yellow[2] * 2
      && yellow[1] > yellow[2] * 2
    ) {
      observed.blue = blue
      observed.yellow = yellow
    }
  }

  const patchNames = ['frame', 'grey', 'white', 'red', 'green']
  if (observed.blue && observed.yellow) patchNames.push('blue', 'yellow')
  const heldOut = ['red', 'green']
  if (observed.blue && observed.yellow) heldOut.push('blue', 'yellow')
  const deltaEBefore = heldOut.reduce((sum, name) =>
    sum + deltaE(observed[name], TRUE_RGB[name]), 0) / heldOut.length
  const deltaEAfter = heldOut.reduce((sum, name) => {
    const trainingNames = patchNames.filter((candidate) => candidate !== name)
    const matrix = fitMatrix(trainingNames, Object.fromEntries(
      trainingNames.map((patch) => [patch, toneColour(observed[patch], luts)]),
    ))
    return sum + deltaE(
      applyMatrix(matrix, toneColour(observed[name], luts)),
      TRUE_RGB[name],
    )
  }, 0) / heldOut.length
  const matrix = fitMatrix(patchNames, Object.fromEntries(
    patchNames.map((name) => [name, toneColour(observed[name], luts)]),
  ))
  const correctedRotated = new Uint8Array(rotated.length)
  for (let pixel = 0; pixel < rotated.length; pixel += 3) {
    const toned = toneColour([rotated[pixel], rotated[pixel + 1], rotated[pixel + 2]], luts)
    const mapped = applyMatrix(matrix, toned)
    correctedRotated[pixel] = Math.round(Math.max(0, Math.min(255, mapped[0])))
    correctedRotated[pixel + 1] = Math.round(Math.max(0, Math.min(255, mapped[1])))
    correctedRotated[pixel + 2] = Math.round(Math.max(0, Math.min(255, mapped[2])))
  }
  const correctedRgb = rotateRgb(correctedRotated, (4 - best.rotation) % 4)
  const white = observed.white
  const whiteLum = luminance(white)
  const exposure = whiteLum < 50
    ? 'dark'
    : Math.min(...white) >= 250
      ? 'clipped'
      : whiteLum < 100
        ? 'dim'
        : Math.max(...white) > 248
          ? 'bright'
          : 'ok'
  const redBlueRatio = white[0] / Math.max(white[2], 1)
  const cast = redBlueRatio > 1.12 ? 'warm' : redBlueRatio < 0.9 ? 'cool' : 'neutral'
  return {
    cardFound: true,
    squaredRgb,
    correctedRgb,
    exposure,
    cast,
    cctK: cct(white),
    deltaEBefore,
    deltaEAfter,
    bbox: toOriginalBox(best),
  }
}

export function resizeAreaRgb(rgb: Uint8Array, sourceSize: number, targetSize: number): Float32Array {
  const output = new Float32Array(targetSize * targetSize * 3)
  const ratio = sourceSize / targetSize
  for (let targetY = 0; targetY < targetSize; targetY += 1) {
    const top = targetY * ratio
    const bottom = (targetY + 1) * ratio
    const firstY = Math.floor(top)
    const lastY = Math.ceil(bottom)
    for (let targetX = 0; targetX < targetSize; targetX += 1) {
      const left = targetX * ratio
      const right = (targetX + 1) * ratio
      const firstX = Math.floor(left)
      const lastX = Math.ceil(right)
      const totals = [0, 0, 0]
      let weightTotal = 0
      for (let sourceY = firstY; sourceY < lastY; sourceY += 1) {
        const heightWeight = Math.min(bottom, sourceY + 1) - Math.max(top, sourceY)
        for (let sourceX = firstX; sourceX < lastX; sourceX += 1) {
          const widthWeight = Math.min(right, sourceX + 1) - Math.max(left, sourceX)
          const weight = heightWeight * widthWeight
          const source = (sourceY * sourceSize + sourceX) * 3
          for (let channel = 0; channel < 3; channel += 1) totals[channel] += rgb[source + channel] * weight
          weightTotal += weight
        }
      }
      const target = (targetY * targetSize + targetX) * 3
      for (let channel = 0; channel < 3; channel += 1) output[target + channel] = totals[channel] / weightTotal
    }
  }
  return output
}
