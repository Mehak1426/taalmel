import { describe, expect, it, vi } from 'vitest'
import { containBox, countState, frameIndexAt } from '../src/lib/pose.js'
import { PollTimeoutError, pollUntil } from '../src/lib/poll.js'
import { parseTiming, validateVideoFile } from '../src/lib/validation.js'

describe('validateVideoFile', () => {
  const f = (type, size) => ({ type, size, name: 'x' })
  it('accepts mp4/webm/mov within the limit', () => {
    expect(validateVideoFile(f('video/mp4', 10), 100).ok).toBe(true)
    expect(validateVideoFile(f('video/quicktime', 10), 100).ok).toBe(true)
  })
  it('rejects other types, empty and oversized files', () => {
    expect(validateVideoFile(f('image/png', 10), 100).code).toBe('type')
    expect(validateVideoFile(f('video/mp4', 0), 100).code).toBe('empty')
    expect(validateVideoFile(f('video/mp4', 101), 100).code).toBe('size')
    expect(validateVideoFile(null, 100).code).toBe('missing')
  })
})

describe('parseTiming', () => {
  it('allows empty fields', () => {
    expect(parseTiming({ bpm: '', firstBeat: '', offset: '' })).toEqual({ timing: {}, errors: {}, ok: true })
  })
  it('converts valid numbers to the API field names', () => {
    expect(parseTiming({ bpm: '100', firstBeat: '1.0', offset: '-0.4' }).timing).toEqual({ bpm: 100, first_beat_sec: 1, rehearsal_offset_sec: -0.4 })
  })
  it('flags impossible values', () => {
    const r = parseTiming({ bpm: '0', firstBeat: '-1', offset: 'abc' })
    expect(r.ok).toBe(false)
    expect(Object.keys(r.errors).sort()).toEqual(['bpm', 'firstBeat', 'offset'])
  })
})

describe('pollUntil', () => {
  it('returns when done', async () => {
    const seq = [{ status: 'queued' }, { status: 'running' }, { status: 'completed' }]
    const fn = vi.fn(async () => seq.shift())
    const out = await pollUntil(fn, { isDone: (s) => s.status === 'completed', intervalMs: 1 })
    expect(out.status).toBe('completed')
    expect(fn).toHaveBeenCalledTimes(3)
  })
  it('times out', async () => {
    let t = 0
    const p = pollUntil(async () => ({ status: 'running' }), { isDone: () => false, intervalMs: 1, timeoutMs: 10, now: () => (t += 6) })
    await expect(p).rejects.toBeInstanceOf(PollTimeoutError)
  })
  it('stops when cancelled', async () => {
    const ctrl = new AbortController()
    const p = pollUntil(async () => { ctrl.abort(); return { status: 'running' } }, { isDone: () => false, intervalMs: 50, signal: ctrl.signal })
    await expect(p).rejects.toThrow(/Abort/)
  })
})

describe('pose helpers', () => {
  const frames = [{ t: 0 }, { t: 0.1 }, { t: 0.2 }, { t: 0.5 }]
  it('finds the nearest frame', () => {
    expect(frameIndexAt(frames, -1)).toBe(0)
    expect(frameIndexAt(frames, 0.14)).toBe(1)
    expect(frameIndexAt(frames, 0.4)).toBe(3)
    expect(frameIndexAt(frames, 9)).toBe(3)
    expect(frameIndexAt([], 1)).toBe(-1)
  })
  it('fits a portrait video into a landscape box', () => {
    expect(containBox(720, 1280, 400, 400)).toEqual({ x: 87.5, y: 0, w: 225, h: 400 })
  })
  it('classifies counts', () => {
    expect(countState({ low_confidence: true, issues: [] })).toBe('low')
    expect(countState({ issues: [{ type: 'posture' }, { type: 'timing' }] })).toBe('both')
    expect(countState({ issues: [] })).toBe('good')
  })
})
