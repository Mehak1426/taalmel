// Ask the server for a job's status every `intervalMs` until it is finished,
// the time limit is reached, or the user leaves the screen (AbortSignal).
export class PollTimeoutError extends Error {
  constructor() {
    super('timeout')
    this.code = 'poll_timeout'
  }
}

export function sleep(ms, signal) {
  return new Promise((resolve, reject) => {
    if (signal?.aborted) return reject(new DOMException('Aborted', 'AbortError'))
    const t = setTimeout(resolve, ms)
    signal?.addEventListener(
      'abort',
      () => {
        clearTimeout(t)
        reject(new DOMException('Aborted', 'AbortError'))
      },
      { once: true },
    )
  })
}

export async function pollUntil(fetchStatus, { isDone, intervalMs = 2000, timeoutMs = 300000, signal, onUpdate, now = Date.now } = {}) {
  const start = now()
  for (;;) {
    if (signal?.aborted) throw new DOMException('Aborted', 'AbortError')
    const status = await fetchStatus()
    onUpdate?.(status)
    if (isDone(status)) return status
    if (now() - start >= timeoutMs) throw new PollTimeoutError()
    await sleep(intervalMs, signal)
  }
}
