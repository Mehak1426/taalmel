import { describe, expect, it } from 'vitest'
import { ApiError, createApiClient } from '../src/api/client.js'

function fakeFetch(routes) {
  const log = []
  const fn = async (url, opts = {}) => {
    log.push({ url, opts })
    for (const [pattern, handler] of routes) {
      if (url.includes(pattern)) {
        const out = typeof handler === 'function' ? handler(url, opts) : handler
        if (out instanceof Error) throw out
        return { ok: out.status < 400, status: out.status, json: async () => out.body }
      }
    }
    return { ok: false, status: 404, json: async () => ({ error: { code: 'not_found', message: 'nope' } }) }
  }
  fn.log = log
  return fn
}

describe('API client', () => {
  it('creates a session, uploads with presigned POST (file last) and polls the job', async () => {
    let polls = 0
    const f = fakeFetch([
      ['/v1/sessions/abc/uploads', { status: 201, body: { object_key: 'k1', upload: { url: 'https://s3.test/bucket', fields: { key: 'k1', policy: 'p' } } } }],
      ['https://s3.test/bucket', { status: 204, body: null }],
      ['/jobs/j1/result', { status: 200, body: { summary: { posture_score: 90 } } }],
      ['/jobs/j1', () => ({ status: 200, body: { status: ++polls < 2 ? 'running' : 'completed' } })],
      ['/v1/sessions/abc/jobs', { status: 202, body: { job_id: 'j1', status: 'queued' } }],
      ['/v1/sessions', { status: 201, body: { session_id: 'abc', session_token: 'tok' } }],
    ])
    const c = createApiClient('http://api', f)
    const pose = { schema_version: 'taalmel.pose.v1', frames: [] }
    const { jobId, result } = await c.runAnalysis({ inputs: { referencePose: pose, rehearsalPose: pose }, timing: { bpm: 100 } }, {})
    expect(jobId).toBe('j1')
    expect(result.summary.posture_score).toBe(90)
    const upload = f.log.find((l) => l.url === 'https://s3.test/bucket')
    const keys = [...upload.opts.body.keys()]
    expect(keys.at(-1)).toBe('file')
    const jobCall = f.log.find((l) => l.url.endsWith('/v1/sessions/abc/jobs'))
    expect(jobCall.opts.headers['X-Session-Token']).toBe('tok')
    expect(JSON.parse(jobCall.opts.body).timing).toEqual({ bpm: 100 })
  }, 10000)

  it('turns a failed job into an ApiError with the server code', async () => {
    const f = fakeFetch([
      ['/jobs/j1', { status: 200, body: { status: 'failed', error: { code: 'pose_format_error', message: 'bad pose' } } }],
      ['/v1/sessions/abc/jobs', { status: 202, body: { job_id: 'j1' } }],
      ['/v1/sessions', { status: 201, body: { session_id: 'abc', session_token: 'tok' } }],
    ])
    const c = createApiClient('http://api', f)
    await expect(c.runAnalysis({ sample: 'rehearsal_late' }, {})).rejects.toMatchObject({ code: 'pose_format_error' })
  })

  it('reports network failures clearly', async () => {
    const c = createApiClient('http://api', async () => { throw new TypeError('Failed to fetch') })
    await expect(c.health()).rejects.toBeInstanceOf(ApiError)
    await expect(c.health()).rejects.toMatchObject({ code: 'network_error' })
  })
})
