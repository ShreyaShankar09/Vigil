import { copyFileSync, mkdirSync, readdirSync } from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const scriptDir = path.dirname(fileURLToPath(import.meta.url))
const frontendDir = path.resolve(scriptDir, '..')
const backendMlDir = path.resolve(frontendDir, '..', 'narcotrace-backend', 'app', 'ml')
const modelDir = path.join(frontendDir, 'public', 'models')
const wasmDir = path.join(frontendDir, 'public', 'wasm')
const runtimeWasmDir = path.join(frontendDir, 'node_modules', '@tensorflow', 'tfjs-tflite', 'wasm')

mkdirSync(modelDir, { recursive: true })
mkdirSync(wasmDir, { recursive: true })

for (const filename of ['narcotrace_cnn_fp32.tflite', 'model_card.json']) {
  copyFileSync(path.join(backendMlDir, 'models', filename), path.join(modelDir, filename))
}

for (const filename of readdirSync(runtimeWasmDir)) {
  copyFileSync(path.join(runtimeWasmDir, filename), path.join(wasmDir, filename))
}
