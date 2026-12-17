import { useState } from 'react'
import { config } from '../config.js'
import { parseTiming, validateVideoFile } from '../lib/validation.js'
import { SAMPLE_NAMES } from '../api/mock.js'

function FilePicker({ id, label, file, error, onFile, text }) {
  return (
    <div className="file-picker">
      <label htmlFor={id} className="file-label">{label}</label>
      <input id={id} type="file" accept="video/mp4,video/webm,video/quicktime" onChange={(e) => onFile(e.target.files?.[0] || null)} />
      <p className="hint">{file ? `${file.name} · ${(file.size / 1024 / 1024).toFixed(1)} MB` : text.fileHint}</p>
      {error && <p className="error" role="alert">{text.errors[error] || text.errors.generic}</p>}
    </div>
  )
}

export default function UploadScreen({ text, mode, onAnalyse, onSample }) {
  const [files, setFiles] = useState({ reference: null, rehearsal: null })
  const [errors, setErrors] = useState({})
  const [consent, setConsent] = useState(false)
  const [useMusic, setUseMusic] = useState(true)
  const [timingInput, setTimingInput] = useState({ bpm: '', firstBeat: '', offset: '' })
  const [sample, setSample] = useState('rehearsal_wrong_arm')

  const setFile = (key) => (file) => {
    const v = validateVideoFile(file, config.maxVideoBytes)
    setErrors((e) => ({ ...e, [key]: v.ok ? null : v.code }))
    setFiles((f) => ({ ...f, [key]: v.ok ? file : null }))
  }
  const parsed = parseTiming(timingInput)
  const ready = files.reference && files.rehearsal && consent && parsed.ok && mode === 'api'

  return (
    <div className="upload-screen">
      <h2>{text.uploadTitle}</h2>
      {mode === 'mock' && <p className="notice">{text.mockNotice}</p>}
      <form
        className="card upload-form"
        onSubmit={(e) => {
          e.preventDefault()
          if (ready) onAnalyse({ files, timing: parsed.timing, useMusic })
        }}
      >
        <div className="two-col">
          <FilePicker id="ref-file" label={text.referenceLabel} file={files.reference} error={errors.reference} onFile={setFile('reference')} text={text} />
          <FilePicker id="reh-file" label={text.rehearsalLabel} file={files.rehearsal} error={errors.rehearsal} onFile={setFile('rehearsal')} text={text} />
        </div>
        <label className="check">
          <input type="checkbox" checked={consent} onChange={(e) => setConsent(e.target.checked)} />
          <span>{text.consent}</span>
        </label>
        <label className="check">
          <input type="checkbox" checked={useMusic} onChange={(e) => setUseMusic(e.target.checked)} />
          <span>{text.useMusic}</span>
        </label>
        <details className="advanced">
          <summary>{text.advanced}</summary>
          <div className="three-col">
            {[['bpm', text.bpm], ['firstBeat', text.firstBeat], ['offset', text.offset]].map(([k, label]) => (
              <label key={k} className="field">
                <span>{label}</span>
                <input inputMode="decimal" value={timingInput[k]} onChange={(e) => setTimingInput((t) => ({ ...t, [k]: e.target.value }))} />
                {parsed.errors[k] && <span className="error" role="alert">{text.errors[parsed.errors[k]]}</span>}
              </label>
            ))}
          </div>
        </details>
        <button type="submit" className="btn primary" disabled={!ready}>{text.analyse}</button>
      </form>

      <section className="card sample-box" aria-label={text.orSample}>
        <h3>{text.orSample}</h3>
        <div className="sample-row">
          <select aria-label={text.orSample} value={sample} onChange={(e) => setSample(e.target.value)}>
            {SAMPLE_NAMES.map((n) => (
              <option key={n} value={n}>{text.samples[n]}</option>
            ))}
          </select>
          <button type="button" className="btn secondary" onClick={() => onSample(sample)}>{text.trySample}</button>
        </div>
      </section>
    </div>
  )
}
