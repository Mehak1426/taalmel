// Read the shared sample fixtures from disk for tests.
import { readFileSync } from 'node:fs'
import { join } from 'node:path'

const root = join(__dirname, '..', '..', 'tests', 'fixtures', 'sample')
export const fixture = (rel) => JSON.parse(readFileSync(join(root, rel), 'utf-8'))

// A fake API client with the same methods as the real one, backed by fixtures.
export function fakeClient({ failAnalysis } = {}) {
  const calls = []
  return {
    mode: 'mock',
    calls,
    health: async () => ({ status: 'ok' }),
    async runAnalysis({ sample }, { onStage }) {
      calls.push(['runAnalysis', sample])
      if (failAnalysis) { const e = new Error('boom'); e.code = 'network_error'; throw e }
      onStage?.('running')
      return { jobId: 'job-1', result: fixture(`results/${sample}.analysis.json`) }
    },
    async coaching(jobId, lang) {
      calls.push(['coaching', lang])
      return fixture(`mock_api/coaching_rehearsal_wrong_arm.${lang}.json`)
    },
    async adapt(jobId, s, e, lang) {
      calls.push(['adapt', s, e, lang])
      return fixture(`mock_api/adaptation_17_20.${lang}.json`)
    },
    async decide(id, d) {
      calls.push(['decide', d])
      return { adaptation_id: id, status: d === 'accept' ? 'accepted' : 'kept_original' }
    },
    async runPractice() {
      calls.push(['runPractice'])
      return { jobId: 'job-2', result: fixture('results/practice_alternative.analysis.json') }
    },
  }
}
