// MOCK mode: no backend. Everything comes from the sample fixtures that the
// REAL engine computed earlier on synthetic stick figures
// (scripts/generate_fixtures.py). The UI labels this clearly as sample data.
// It is for frontend development only and must never be presented as live
// cloud processing.
import referenceUrl from '../../../tests/fixtures/sample/reference.pose.json?url'
import manifestUrl from '../../../tests/fixtures/sample/manifest.json?url'
import { sleep } from '../lib/poll.js'

const poseUrls = import.meta.glob('../../../tests/fixtures/sample/rehearsal_*.pose.json', { query: '?url', import: 'default', eager: true })
const resultUrls = import.meta.glob('../../../tests/fixtures/sample/results/*.json', { query: '?url', import: 'default', eager: true })
const mockUrls = import.meta.glob('../../../tests/fixtures/sample/mock_api/*.json', { query: '?url', import: 'default', eager: true })

const byName = (urls, name) => {
  const hit = Object.entries(urls).find(([path]) => path.endsWith(`/${name}`))
  if (!hit) throw new Error(`sample file missing: ${name}`)
  return hit[1]
}
const getJson = async (url) => (await fetch(url)).json()

export const SAMPLE_NAMES = ['rehearsal_correct', 'rehearsal_late', 'rehearsal_wrong_arm', 'rehearsal_mirrored', 'rehearsal_low_visibility']

export async function loadSamplePoses(name) {
  const [reference, rehearsal] = await Promise.all([getJson(referenceUrl), getJson(byName(poseUrls, `${name}.pose.json`))])
  return { reference, rehearsal }
}

export async function loadManifest() {
  return getJson(manifestUrl)
}

export function createMockClient({ delayMs = 600 } = {}) {
  const jobs = {}
  return {
    mode: 'mock',
    health: async () => ({ status: 'ok', mode: 'mock', languages: ['en', 'hi'], samples_enabled: true }),

    async runAnalysis({ sample }, { onStage, signal } = {}) {
      if (!sample) {
        const e = new Error('Mock mode can only show the sample data. Set VITE_API_MODE=api to analyse your own videos.')
        e.code = 'mock_needs_sample'
        throw e
      }
      for (const st of ['queued', 'running']) {
        onStage?.(st)
        await sleep(delayMs, signal)
      }
      const result = await getJson(byName(resultUrls, `${sample}.analysis.json`))
      jobs[result.job_id] = sample
      return { jobId: result.job_id, result }
    },

    async coaching(jobId, language) {
      const name = jobs[jobId] || 'rehearsal_correct'
      return getJson(byName(mockUrls, `coaching_${name}.${language}.json`))
    },

    async adapt(jobId, startCount, endCount, language) {
      if (startCount !== 17 || endCount !== 20) {
        const e = new Error('In sample mode only counts 17-20 have a prepared suggestion. Use the API mode for any section.')
        e.code = 'mock_only_17_20'
        throw e
      }
      return getJson(byName(mockUrls, `adaptation_17_20.${language}.json`))
    },

    async decide(adaptationId, decision) {
      return { adaptation_id: adaptationId, status: decision === 'accept' ? 'accepted' : 'kept_original' }
    },

    async runPractice(_args, { onStage, signal } = {}) {
      for (const st of ['queued', 'running']) {
        onStage?.(st)
        await sleep(delayMs, signal)
      }
      const result = await getJson(byName(resultUrls, 'practice_alternative.analysis.json'))
      jobs[result.job_id] = 'practice_alternative'
      return { jobId: result.job_id, result }
    },

    async practicePoses() {
      return getJson(byName(poseUrls, 'rehearsal_practice_alternative.pose.json'))
    },
  }
}
