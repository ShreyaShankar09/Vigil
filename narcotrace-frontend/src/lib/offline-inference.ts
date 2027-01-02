import '@tensorflow/tfjs-backend-cpu'
import * as tf from '@tensorflow/tfjs-core'
import { loadTFLiteModel, setWasmPath } from '@tensorflow/tfjs-tflite'
import type { AnalysisNotice, AnalyzeResponse, KitInfo } from '@/types'
import { calibrateRgb, resizeAreaRgb } from '@/lib/offline-calibration'
import { decideOffline } from '@/lib/offline-policy'

interface ModelCard {
  name: string
  version: string
  status: string
  classes: string[]
  input: number[]
}

interface OfflineModel {
  card: ModelCard
  model: Awaited<ReturnType<typeof loadTFLiteModel>>
}

const MODEL_URL = '/models/narcotrace_cnn_fp32.tflite'
const CARD_URL = '/models/model_card.json'
const CANON = 224
const MODEL_SIZE = 96
const COLOUR_LABELS: Record<string, string> = {
  blue: 'Blue',
  purple: 'Purple',
  purple_black: 'Purple-black',
  orange_brown: 'Orange-brown',
  orange_red: 'Orange-red',
  no_reaction: 'No colour change',
  partial: 'Partial',
  unreadable: 'Unreadable',
}
let offlineModelPromise: Promise<OfflineModel> | null = null

function getOfflineModel(): Promise<OfflineModel> {
  if (!offlineModelPromise) {
    offlineModelPromise = (async () => {
      const cardResponse = await fetch(CARD_URL)
      if (!cardResponse.ok) throw new Error('Offline model metadata is unavailable')
      const card = await cardResponse.json() as ModelCard
      if (!Array.isArray(card.classes) || card.classes.length !== 8 || card.input.join(',') !== '1,96,96,3') {
        throw new Error('Offline model metadata does not match the supported model')
      }
      setWasmPath('/wasm/')
      await tf.setBackend('cpu')
      await tf.ready()
      return {
        card,
        model: await loadTFLiteModel(MODEL_URL, { numThreads: 1 }),
      }
    })().catch((error: unknown) => {
      offlineModelPromise = null
      throw error
    })
  }
  return offlineModelPromise
}

async function squareImage(blob: Blob): Promise<Uint8Array> {
  const image = await createImageBitmap(blob)
  try {
    const side = Math.min(image.width, image.height)
    const left = Math.floor((image.width - side) / 2)
    const top = Math.floor((image.height - side) / 2)
    const canvas = document.createElement('canvas')
    canvas.width = CANON
    canvas.height = CANON
    const context = canvas.getContext('2d', { willReadFrequently: true })
    if (!context) throw new Error('Image processing is unavailable')
    context.imageSmoothingEnabled = true
    context.imageSmoothingQuality = 'high'
    context.drawImage(image, left, top, side, side, 0, 0, CANON, CANON)
    const pixels = context.getImageData(0, 0, CANON, CANON).data
    const rgb = new Uint8Array(CANON * CANON * 3)
    for (let source = 0, target = 0; source < pixels.length; source += 4, target += 3) {
      rgb[target] = pixels[source]
      rgb[target + 1] = pixels[source + 1]
      rgb[target + 2] = pixels[source + 2]
    }
    return rgb
  } finally {
    image.close()
  }
}

function imageDataUrl(rgb: Uint8Array): string {
  const canvas = document.createElement('canvas')
  canvas.width = CANON
  canvas.height = CANON
  const context = canvas.getContext('2d')
  if (!context) throw new Error('Image preview is unavailable')
  const pixels = context.createImageData(CANON, CANON)
  for (let source = 0, target = 0; source < rgb.length; source += 3, target += 4) {
    pixels.data[target] = rgb[source]
    pixels.data[target + 1] = rgb[source + 1]
    pixels.data[target + 2] = rgb[source + 2]
    pixels.data[target + 3] = 255
  }
  context.putImageData(pixels, 0, 0)
  return canvas.toDataURL('image/jpeg', 0.88)
}

function predict(input: Float32Array, model: OfflineModel): number[] {
  const inputTensor = tf.tensor(input, [1, MODEL_SIZE, MODEL_SIZE, 3], 'float32')
  let output: tf.Tensor | tf.Tensor[] | tf.NamedTensorMap
  try {
    output = model.model.predict(inputTensor)
  } finally {
    inputTensor.dispose()
  }
  if (!(output instanceof tf.Tensor)) {
    if (Array.isArray(output)) output.forEach((tensor) => tensor.dispose())
    else Object.values(output).forEach((tensor) => tensor.dispose())
    throw new Error('Offline model returned an unsupported output')
  }
  try {
    return Array.from(output.dataSync())
  } finally {
    output.dispose()
  }
}

export async function analyzeImageOffline(
  blob: Blob,
  kit: KitInfo,
  secondsSinceReagent: number | null,
): Promise<AnalyzeResponse> {
  if (!kit.expected_colors || !kit.ambiguous_colors) {
    throw new Error('Offline kit policy is unavailable; connect to refresh kit data')
  }
  const [model, squaredRgb] = await Promise.all([getOfflineModel(), squareImage(blob)])
  const calibration = calibrateRgb(squaredRgb)
  const tensor = resizeAreaRgb(calibration.correctedRgb, CANON, MODEL_SIZE)
  const probabilities = predict(tensor, model)
  if (probabilities.length !== model.card.classes.length || probabilities.some((value) => !Number.isFinite(value))) {
    throw new Error('Offline model returned invalid class probabilities')
  }
  let predictedIndex = 0
  for (let index = 1; index < probabilities.length; index += 1) {
    if (probabilities[index] > probabilities[predictedIndex]) predictedIndex = index
  }
  const colourClass = model.card.classes[predictedIndex]
  const confidence = probabilities[predictedIndex]
  const decision = decideOffline(
    kit,
    colourClass,
    confidence,
    calibration.cardFound,
    calibration.exposure,
    kit.read_window_s,
    secondsSinceReagent,
  )
  const reasons = decision.reasons
  const warnings: AnalysisNotice[] = []
  if (calibration.cardFound && calibration.exposure === 'dim') warnings.push({ code: 'EXPOSURE_DIM' })
  if (calibration.cardFound && calibration.exposure === 'bright') warnings.push({ code: 'EXPOSURE_BRIGHT' })
  if (calibration.deltaEAfter !== null && calibration.deltaEAfter > 12) {
    warnings.push({ code: 'CALIBRATION_RESIDUAL_HIGH', max_delta_e: 12 })
  }
  return {
    verdict: decision.verdict,
    reaction_color: COLOUR_LABELS[colourClass] ?? colourClass,
    reasons,
    warnings,
    colour_class: colourClass,
    confidence: Math.round(confidence * 1000) / 10,
    probs: Object.fromEntries(model.card.classes.map((name, index) => [
      name,
      Math.round(probabilities[index] * 10000) / 10000,
    ])),
    kit: {
      id: kit.id,
      reagent: kit.reagent,
      chart_verified: kit.chart_verified,
      read_window_s: kit.read_window_s,
      candidates_by_colour: kit.candidates_by_colour,
      note: 'Presumptive colour tests are screening only; confirmatory laboratory testing is required.',
    },
    calibration: {
      card_found: calibration.cardFound,
      exposure: calibration.exposure,
      cast: calibration.cast,
      cct_k: calibration.cctK === null ? null : Math.round(calibration.cctK),
      delta_e_before: calibration.deltaEBefore === null ? null : Math.round(calibration.deltaEBefore * 10) / 10,
      delta_e_after: calibration.deltaEAfter === null ? null : Math.round(calibration.deltaEAfter * 10) / 10,
      bbox: calibration.bbox,
    },
    images: {
      raw: imageDataUrl(calibration.squaredRgb),
      calibrated: imageDataUrl(calibration.correctedRgb),
    },
    model: {
      name: model.card.name,
      version: `${model.card.version}+local`,
      status: model.card.status,
    },
  }
}
