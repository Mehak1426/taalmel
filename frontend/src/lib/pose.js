// Helpers for drawing MediaPipe skeletons on a <canvas>.

// Bones to draw (pairs of landmark indices). Face points are drawn as a head circle.
export const CONNECTIONS = [
  [11, 12], [11, 13], [13, 15], [12, 14], [14, 16], [15, 19], [16, 20],
  [11, 23], [12, 24], [23, 24], [23, 25], [25, 27], [24, 26], [26, 28],
  [27, 29], [28, 30], [27, 31], [28, 32], [29, 31], [30, 32],
]
export const VISIBILITY_THRESHOLD = 0.5

// Index of the frame whose time is closest to `t` (frames sorted by t).
export function frameIndexAt(frames, t) {
  if (!frames?.length) return -1
  let lo = 0
  let hi = frames.length - 1
  if (t <= frames[0].t) return 0
  if (t >= frames[hi].t) return hi
  while (hi - lo > 1) {
    const mid = (lo + hi) >> 1
    if (frames[mid].t <= t) lo = mid
    else hi = mid
  }
  return t - frames[lo].t <= frames[hi].t - t ? lo : hi
}

// Convert a landmark to canvas pixels.
// space "image": [x, y, z, vis] with x, y in 0..1 of the video frame (pose files).
// space "torso": [x, y, vis] with hip centre at 0,0 and torso length 1 (adaptation previews).
export function toPoint(lm, space, box) {
  if (!lm) return null
  if (space === 'image') {
    const vis = lm[3] ?? 1
    return { x: box.x + lm[0] * box.w, y: box.y + lm[1] * box.h, vis }
  }
  const unit = box.h / 4.2 // torso length in pixels; the figure is ~4 torso lengths tall
  return { x: box.x + box.w / 2 + lm[0] * unit, y: box.y + box.h * 0.55 + lm[1] * unit, vis: lm[2] ?? 1 }
}

// Fit a (srcW x srcH) picture inside a (w x h) canvas, like CSS object-fit: contain.
export function containBox(srcW, srcH, w, h) {
  const scale = Math.min(w / srcW, h / srcH)
  const bw = srcW * scale
  const bh = srcH * scale
  return { x: (w - bw) / 2, y: (h - bh) / 2, w: bw, h: bh }
}

export function drawSkeleton(ctx, landmarks, space, box, { color = '#F2A93B', lineWidth = 4, highlight = [] } = {}) {
  if (!landmarks) return
  const pts = landmarks.map((lm) => toPoint(lm, space, box))
  ctx.lineCap = 'round'
  for (const [a, b] of CONNECTIONS) {
    const p = pts[a]
    const q = pts[b]
    if (!p || !q || p.vis < VISIBILITY_THRESHOLD || q.vis < VISIBILITY_THRESHOLD) continue
    ctx.strokeStyle = highlight.includes(a) || highlight.includes(b) ? '#E4572E' : color
    ctx.lineWidth = lineWidth
    ctx.beginPath()
    ctx.moveTo(p.x, p.y)
    ctx.lineTo(q.x, q.y)
    ctx.stroke()
  }
  const nose = pts[0]
  const ls = pts[11]
  const rs = pts[12]
  if (nose && nose.vis >= VISIBILITY_THRESHOLD && ls && rs) {
    const r = Math.max(6, Math.hypot(ls.x - rs.x, ls.y - rs.y) * 0.28)
    ctx.strokeStyle = color
    ctx.lineWidth = lineWidth
    ctx.beginPath()
    ctx.arc(nose.x, nose.y, r, 0, Math.PI * 2)
    ctx.stroke()
  }
}

// Landmark indices for a joint name, used to highlight the joint with a mistake.
export const JOINT_LANDMARKS = {
  left_shoulder: [11, 13], right_shoulder: [12, 14], left_elbow: [13, 15], right_elbow: [14, 16],
  left_hip: [23, 25], right_hip: [24, 26], left_knee: [25, 27], right_knee: [26, 28],
  left_ankle: [27, 31], right_ankle: [28, 32],
}

// Status of one count for the timeline colours.
export function countState(c) {
  if (c.low_confidence) return 'low'
  const posture = c.issues.some((i) => i.type === 'posture')
  const timing = c.issues.some((i) => i.type === 'timing')
  if (posture && timing) return 'both'
  if (posture) return 'posture'
  if (timing) return 'timing'
  return 'good'
}
