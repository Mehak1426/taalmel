// Copies MediaPipe's WebAssembly files from node_modules into public/ so the
// app serves them itself (no CDN needed). Runs automatically before
// `npm run dev` and `npm run build`. The copied folder is git-ignored.
import { cpSync, existsSync, mkdirSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'

const here = dirname(fileURLToPath(import.meta.url))
const src = join(here, '..', 'node_modules', '@mediapipe', 'tasks-vision', 'wasm')
const dest = join(here, '..', 'public', 'mediapipe', 'wasm')
if (!existsSync(src)) {
  console.error('MediaPipe is not installed. Run `npm install` in the frontend folder first.')
  process.exit(1)
}
mkdirSync(dest, { recursive: true })
cpSync(src, dest, { recursive: true })
console.log('Copied MediaPipe WebAssembly files to public/mediapipe/wasm')
