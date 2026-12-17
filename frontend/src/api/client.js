// Real API client (local backend or AWS). See contracts/openapi.yaml.
import { config } from '../config.js'
import { pollUntil } from '../lib/poll.js'

export class ApiError extends Error {
  constructor(status, code, message) {
    super(message)
    this.status = status
    this.code = code
  }
}

export function createApiClient(baseUrl = config.apiBaseUrl, fetchImpl = (...a) => fetch(...a)) {
  let session = null

  async function call(method, path, body) {
    const headers = { 'Content-Type': 'application/json' }
    if (session) headers['X-Session-Token'] = session.session_token
    let res
    try {
      res = await fetchImpl(`${baseUrl}${path}`, { method, headers, body: body ? JSON.stringify(body) : undefined })
    } catch {
      throw new ApiError(0, 'network_error', 'Could not reach the TaalMel server.')
    }
    const data = await res.json().catch(() => ({}))
    if (!res.ok) throw new ApiError(res.status, data?.error?.code || 'http_error', data?.error?.message || `HTTP ${res.status}`)
    return data
  }

  async function ensureSession() {
    if (!session) session = await call('POST', '/v1/sessions')
    return session
  }
  const s = (p) => `/v1/sessions/${session.session_id}${p}`

  async function upload(kind, blob, contentType) {
    await ensureSession()
    const info = await call('POST', s('/uploads'), { kind, content_type: contentType, size_bytes: blob.size })
    const form = new FormData()
    for (const [k, v] of Object.entries(info.upload.fields)) form.append(k, v)
    form.append('file', blob) // must be the LAST field for S3
    let res
    try {
      res = await fetchImpl(info.upload.url, { method: 'POST', body: form })
    } catch {
      throw new ApiError(0, 'upload_failed', 'The upload did not reach storage.')
    }
    if (!res.ok) throw new ApiError(res.status, 'upload_failed', `Upload failed (HTTP ${res.status}).`)
    return info.object_key
  }

  async function waitForJob(jobId, { signal, onStatus } = {}) {
    const final = await pollUntil(() => call('GET', s(`/jobs/${jobId}`)), {
      isDone: (st) => st.status === 'completed' || st.status === 'failed',
      intervalMs: config.pollIntervalMs,
      timeoutMs: config.pollTimeoutMs,
      signal,
      onUpdate: onStatus,
    })
    if (final.status === 'failed') throw new ApiError(422, final.error?.code || 'job_failed', final.error?.message || 'The analysis failed.')
    return call('GET', s(`/jobs/${jobId}/result`))
  }

  const jsonBlob = (obj) => new Blob([JSON.stringify(obj)], { type: 'application/json' })

  async function uploadInputs({ referencePose, rehearsalPose, referenceVideo, rehearsalVideo }, onStage) {
    onStage?.('uploading')
    const keys = {
      reference_pose_key: referencePose ? await upload('reference_pose', jsonBlob(referencePose), 'application/json') : undefined,
      rehearsal_pose_key: await upload('rehearsal_pose', jsonBlob(rehearsalPose), 'application/json'),
    }
    if (referenceVideo) keys.reference_video_key = await upload('reference_video', referenceVideo, referenceVideo.type)
    if (rehearsalVideo) keys.rehearsal_video_key = await upload('rehearsal_video', rehearsalVideo, rehearsalVideo.type)
    return keys
  }

  return {
    mode: 'api',
    health: () => call('GET', '/v1/health'),

    async runAnalysis({ sample, inputs, timing }, { onStage, signal } = {}) {
      await ensureSession()
      const body = sample ? { sample } : { ...(await uploadInputs(inputs, onStage)), timing }
      onStage?.('queued')
      const job = await call('POST', s('/jobs'), body)
      const result = await waitForJob(job.job_id, { signal, onStatus: (st) => onStage?.(st.status) })
      return { jobId: job.job_id, result }
    },

    coaching: (jobId, language) => call('POST', s('/coach'), { job_id: jobId, language }),
    adapt: (jobId, startCount, endCount, language) =>
      call('POST', s('/adapt'), { job_id: jobId, start_count: startCount, end_count: endCount, language }),
    decide: (adaptationId, decision) => call('POST', s(`/adapt/${adaptationId}/decision`), { decision }),

    async runPractice({ adaptationId, sample, inputs, timing }, { onStage, signal } = {}) {
      await ensureSession()
      let body = { adaptation_id: adaptationId }
      if (!sample) {
        const keys = await uploadInputs({ rehearsalPose: inputs.rehearsalPose, rehearsalVideo: inputs.rehearsalVideo }, onStage)
        body = { ...body, rehearsal_pose_key: keys.rehearsal_pose_key, rehearsal_video_key: keys.rehearsal_video_key, timing }
      }
      onStage?.('queued')
      const job = await call('POST', s('/practice'), body)
      const result = await waitForJob(job.job_id, { signal, onStatus: (st) => onStage?.(st.status) })
      return { jobId: job.job_id, result }
    },
  }
}
