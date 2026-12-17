// Frontend settings, read from Vite environment variables (frontend/.env.local).
const env = import.meta.env

export const config = {
  apiMode: env.VITE_API_MODE === 'api' ? 'api' : 'mock',
  apiBaseUrl: (env.VITE_API_BASE_URL || 'http://localhost:8787').replace(/\/$/, ''),
  poseModelUrl:
    env.VITE_POSE_MODEL_URL ||
    'https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_lite/float16/1/pose_landmarker_lite.task',
  wasmUrl: env.VITE_MEDIAPIPE_WASM_URL || '/mediapipe/wasm',
  extractionFps: 15,
  maxVideoBytes: 50 * 1024 * 1024,
  maxVideoSeconds: 60,
  pollIntervalMs: 2000,
  pollTimeoutMs: 5 * 60 * 1000,
}
