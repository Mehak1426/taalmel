import { useState } from 'react'
import { config } from '../config.js'
import { validateVideoFile } from '../lib/validation.js'

// Score of each count in the adapted section, before vs after.
function SectionComparison({ before, after, seg, text }) {
  const rows = []
  for (let n = seg.start_count; n <= seg.end_count; n++) {
    const b = before.counts.find((c) => c.count === n)?.posture.score
    const a = after.counts.find((c) => c.count === n)?.posture.score
    rows.push({ n, b, a })
  }
  const f = (v) => (v === null || v === undefined ? '-' : Math.round(v))
  return (
    <table className="compare-table">
      <caption>{text.sectionScores}</caption>
      <thead><tr><th>{text.beat}</th><th>{text.before}</th><th>{text.after}</th></tr></thead>
      <tbody>{rows.map((r) => <tr key={r.n}><td>{r.n}</td><td>{f(r.b)}</td><td>{f(r.a)}</td></tr>)}</tbody>
    </table>
  )
}

export default function PracticeScreen({ mode, isSample, text, onRun, practiceResult, originalResult, adaptation, onBack, busy }) {
  const [file, setFile] = useState(null)
  const [error, setError] = useState(null)
  const seg = adaptation.segment
  return (
    <div className="practice">
      <button type="button" className="link back" onClick={onBack}>← {text.back}</button>
      <h2>{text.practiceTitle}</h2>
      <p>{text.practiceHelp}</p>
      {!practiceResult && (
        <div className="card">
          {mode === 'api' && !isSample && (
            <div className="file-picker">
              <label htmlFor="practice-file" className="file-label">{text.rehearsalLabel}</label>
              <input id="practice-file" type="file" accept="video/mp4,video/webm,video/quicktime" onChange={(e) => {
                const f = e.target.files?.[0] || null
                const v = validateVideoFile(f, config.maxVideoBytes)
                setError(v.ok ? null : v.code)
                setFile(v.ok ? f : null)
              }} />
              {error && <p className="error" role="alert">{text.errors[error]}</p>}
              <button type="button" className="btn primary" disabled={!file || busy} onClick={() => onRun({ file })}>{text.compareAgain}</button>
            </div>
          )}
          {(mode === 'mock' || isSample) && (
            <button type="button" className="btn primary" disabled={busy} onClick={() => onRun({ sample: true })}>{text.practiceSample}</button>
          )}
        </div>
      )}
      {practiceResult && <SectionComparison before={originalResult} after={practiceResult} seg={seg} text={text} />}
    </div>
  )
}
