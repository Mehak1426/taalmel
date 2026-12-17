// File checks done in the browser BEFORE anything is uploaded.
// The server checks again (never trust the browser alone).
export const ALLOWED_VIDEO_TYPES = ['video/mp4', 'video/webm', 'video/quicktime']

export function validateVideoFile(file, maxBytes) {
  if (!file) return { ok: false, code: 'missing' }
  if (!ALLOWED_VIDEO_TYPES.includes(file.type)) return { ok: false, code: 'type' }
  if (file.size <= 0) return { ok: false, code: 'empty' }
  if (file.size > maxBytes) return { ok: false, code: 'size' }
  return { ok: true }
}

// Optional manual timing. Empty fields are allowed (= not given).
export function parseTiming({ bpm, firstBeat, offset }) {
  const out = {}
  const errors = {}
  const num = (v) => (v === '' || v === null || v === undefined ? null : Number(v))
  const b = num(bpm)
  if (b !== null) {
    if (!Number.isFinite(b) || b < 40 || b > 240) errors.bpm = 'bpm'
    else out.bpm = b
  }
  const f = num(firstBeat)
  if (f !== null) {
    if (!Number.isFinite(f) || f < 0 || f > 120) errors.firstBeat = 'firstBeat'
    else out.first_beat_sec = f
  }
  const o = num(offset)
  if (o !== null) {
    if (!Number.isFinite(o) || Math.abs(o) > 60) errors.offset = 'offset'
    else out.rehearsal_offset_sec = o
  }
  return { timing: out, errors, ok: Object.keys(errors).length === 0 }
}
