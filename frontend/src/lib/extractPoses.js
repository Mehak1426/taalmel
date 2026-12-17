// Extract pose landmarks from a video file IN THE BROWSER with MediaPipe.
// The video never leaves the laptop for this step. We step through the video
// at ~15 frames per second, using the real playback timestamp of each frame.
import { config } from '../config.js'

let landmarkerPromise = null

async function getLandmarker() {
  if (!landmarkerPromise) {
    landmarkerPromise = (async () => {
      const { FilesetResolver, PoseLandmarker } = await import('@mediapipe/tasks-vision')
      const fileset = await FilesetResolver.forVisionTasks(config.wasmUrl)
      return PoseLandmarker.createFromOptions(fileset, {
        baseOptions: { modelAssetPath: config.poseModelUrl },
        runningMode: 'VIDEO',
        numPoses: 1,
      })
    })().catch((err) => {
      landmarkerPromise = null
      throw err
    })
  }
  return landmarkerPromise
}

function seek(video, t) {
  return new Promise((resolve, reject) => {
    const done = () => {
      video.removeEventListener('seeked', done)
      video.removeEventListener('error', fail)
      resolve()
    }
    const fail = () => {
      video.removeEventListener('seeked', done)
      reject(new Error('video_seek_failed'))
    }
    video.addEventListener('seeked', done)
    video.addEventListener('error', fail)
    video.currentTime = t
  })
}

function loadVideo(url) {
  return new Promise((resolve, reject) => {
    const video = document.createElement('video')
    video.muted = true
    video.playsInline = true
    video.preload = 'auto'
    video.src = url
    video.onloadeddata = () => resolve(video)
    video.onerror = () => reject(new Error('video_unreadable'))
  })
}

export async function extractPosesFromFile(file, { fps = config.extractionFps, onProgress, signal } = {}) {
  const url = URL.createObjectURL(file)
  try {
    const video = await loadVideo(url)
    if (!Number.isFinite(video.duration) || video.duration <= 0) throw new Error('video_unreadable')
    if (video.duration > config.maxVideoSeconds) {
      const e = new Error('video_too_long')
      e.code = 'video_too_long'
      throw e
    }
    const landmarker = await getLandmarker()
    const frames = []
    let lastMs = -1
    const step = 1 / fps
    for (let t = 0; t <= video.duration; t += step) {
      if (signal?.aborted) throw new DOMException('Aborted', 'AbortError')
      await seek(video, Math.min(t, video.duration - 0.001))
      const ts = video.currentTime
      const ms = Math.max(lastMs + 1, Math.round(ts * 1000)) // timestamps must increase
      lastMs = ms
      const result = landmarker.detectForVideo(video, ms)
      const pose = result?.landmarks?.[0]
      frames.push({
        t: Number(ts.toFixed(4)),
        landmarks: pose && pose.length === 33
          ? pose.map((l) => [round(l.x), round(l.y), round(l.z), round(l.visibility ?? 0, 3)])
          : null,
      })
      onProgress?.(Math.min(1, ts / video.duration))
    }
    // Remove duplicate timestamps (can happen at the very end of a clip).
    const clean = frames.filter((f, i) => i === 0 || f.t > frames[i - 1].t)
    return {
      schema_version: 'taalmel.pose.v1',
      source: 'browser-mediapipe',
      video_key: null,
      fps,
      width: video.videoWidth,
      height: video.videoHeight,
      frames: clean,
    }
  } finally {
    URL.revokeObjectURL(url)
  }
}

function round(v, d = 5) {
  const p = 10 ** d
  return Math.round(v * p) / p
}
