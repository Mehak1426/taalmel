import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { createClient } from './api/index.js'
import { loadSamplePoses } from './api/mock.js'
import AdaptScreen from './components/AdaptScreen.jsx'
import LanguageSelect from './components/LanguageSelect.jsx'
import PracticeScreen from './components/PracticeScreen.jsx'
import ProcessingScreen from './components/ProcessingScreen.jsx'
import ResultsScreen from './components/ResultsScreen.jsx'
import UploadScreen from './components/UploadScreen.jsx'
import { t } from './i18n.js'
import { extractPosesFromFile } from './lib/extractPoses.js'

export default function App({ client: injectedClient }) {
  const client = useMemo(() => injectedClient || createClient(), [injectedClient])
  const [lang, setLang] = useState('en')
  const text = t(lang)
  const [screen, setScreen] = useState('upload')
  const [stage, setStage] = useState(null)
  const [steps, setSteps] = useState(undefined)
  const [progress, setProgress] = useState(null)
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)
  const [run, setRun] = useState(null) // { jobId, result, poses, videos, isSample, timing }
  const [coaching, setCoaching] = useState(null)
  const [adaptation, setAdaptation] = useState(null)
  const [decision, setDecision] = useState(null)
  const [practiceResult, setPracticeResult] = useState(null)
  const abortRef = useRef(null)

  useEffect(() => { document.documentElement.lang = lang }, [lang])

  // Coaching follows the chosen language.
  useEffect(() => {
    if (!run) return
    let alive = true
    setCoaching(null)
    client.coaching(run.jobId, lang).then((c) => alive && setCoaching(c)).catch((e) => alive && setError(e))
    return () => { alive = false }
  }, [run, lang, client])

  const fail = (e) => {
    if (e?.name === 'AbortError') return setScreen('upload')
    setError(e)
    setScreen((s) => (s === 'processing' ? 'upload' : s))
  }

  const begin = () => {
    abortRef.current?.abort()
    abortRef.current = new AbortController()
    setError(null)
    setProgress(null)
    setScreen('processing')
    return abortRef.current.signal
  }

  const startSample = useCallback(async (name) => {
    const signal = begin()
    setSteps(['queued', 'running', 'completed'])
    try {
      setStage('queued')
      const poses = await loadSamplePoses(name)
      const { jobId, result } = await client.runAnalysis({ sample: name }, { onStage: setStage, signal })
      setRun({ jobId, result, poses, videos: null, isSample: true })
      setAdaptation(null)
      setPracticeResult(null)
      setScreen('results')
    } catch (e) { fail(e) }
  }, [client])

  const startAnalyse = useCallback(async ({ files, timing, useMusic }) => {
    const signal = begin()
    setSteps(undefined)
    try {
      setStage('extracting_reference')
      const reference = await extractPosesFromFile(files.reference, { onProgress: setProgress, signal })
      setStage('extracting_rehearsal')
      const rehearsal = await extractPosesFromFile(files.rehearsal, { onProgress: setProgress, signal })
      setProgress(null)
      const inputs = { referencePose: reference, rehearsalPose: rehearsal,
        referenceVideo: useMusic ? files.reference : undefined, rehearsalVideo: useMusic ? files.rehearsal : undefined }
      const { jobId, result } = await client.runAnalysis({ inputs, timing }, { onStage: setStage, signal })
      const videos = { reference: URL.createObjectURL(files.reference), rehearsal: URL.createObjectURL(files.rehearsal) }
      setRun({ jobId, result, poses: { reference, rehearsal }, videos, isSample: false, timing, useMusic })
      setAdaptation(null)
      setPracticeResult(null)
      setScreen('results')
    } catch (e) { fail(e) }
  }, [client])

  const flag = async (start, end) => {
    setBusy(true)
    setError(null)
    try {
      const a = await client.adapt(run.jobId, start, end, lang)
      setAdaptation(a)
      setDecision(a.status || 'proposed')
      setPracticeResult(null)
      setScreen('adapt')
    } catch (e) { setError(e) } finally { setBusy(false) }
  }

  const decide = async (d) => {
    setBusy(true)
    try {
      const r = await client.decide(adaptation.adaptation_id, d)
      setDecision(r.status)
    } catch (e) { setError(e) } finally { setBusy(false) }
  }

  const practise = async ({ sample, file }) => {
    setBusy(true)
    setError(null)
    try {
      let args = { adaptationId: adaptation.adaptation_id, sample: Boolean(sample) }
      if (file) {
        const rehearsalPose = await extractPosesFromFile(file, { onProgress: setProgress })
        args = { ...args, inputs: { rehearsalPose, rehearsalVideo: run.useMusic ? file : undefined }, timing: run.timing }
      }
      const { result } = await client.runPractice(args, { onStage: setStage })
      setPracticeResult(result)
    } catch (e) { setError(e) } finally { setBusy(false) }
  }

  const reset = () => {
    abortRef.current?.abort()
    if (run?.videos) Object.values(run.videos).forEach((u) => URL.revokeObjectURL(u))
    setRun(null)
    setAdaptation(null)
    setPracticeResult(null)
    setError(null)
    setScreen('upload')
  }

  const isSample = run?.isSample || run?.result?.source?.is_sample_data
  const errorText = error ? (text.errors[error.code] || error.message || text.errors.generic) : null

  return (
    <div className="app">
      <header className="site-header">
        <div className="brand">
          <span className="logo" aria-hidden="true" />
          <div>
            <h1>TaalMel</h1>
            <p className="tagline">{text.tagline}</p>
          </div>
        </div>
        <div className="header-actions">
          <LanguageSelect value={lang} onChange={setLang} label={text.language} />
          {screen !== 'upload' && <button type="button" className="btn ghost" onClick={reset}>{text.startOver}</button>}
        </div>
      </header>

      <main>
        {isSample && screen !== 'upload' && screen !== 'processing' && (
          <p className="sample-banner" role="note">{client.mode === 'mock' ? text.sampleBanner : text.sampleBannerApi}</p>
        )}
        {errorText && <p className="error-banner" role="alert">{errorText}</p>}

        {screen === 'upload' && <UploadScreen text={text} mode={client.mode} onAnalyse={startAnalyse} onSample={startSample} />}
        {screen === 'processing' && (
          <ProcessingScreen stage={stage} progress={progress} text={text} onCancel={() => { abortRef.current?.abort(); setScreen('upload') }}
            steps={steps} />
        )}
        {screen === 'results' && run && (
          <ResultsScreen result={run.result} coaching={coaching} poses={run.poses} videos={run.videos} text={text} onFlag={flag} busy={busy} />
        )}
        {screen === 'adapt' && adaptation && (
          <AdaptScreen adaptation={adaptation} lang={lang} text={text} decision={decision} busy={busy}
            onDecision={decide} onPractice={() => setScreen('practice')} onBack={() => setScreen('results')} />
        )}
        {screen === 'practice' && adaptation && (
          <PracticeScreen mode={client.mode} isSample={isSample} text={text} onRun={practise} busy={busy}
            practiceResult={practiceResult} originalResult={run.result} adaptation={adaptation} onBack={() => setScreen('adapt')} />
        )}
      </main>

      <footer className="site-footer"><p>{text.privacy}</p></footer>
    </div>
  )
}
