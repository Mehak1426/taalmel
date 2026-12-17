import { useMemo, useState } from 'react'
import CountTimeline from './CountTimeline.jsx'
import DualPlayer from './DualPlayer.jsx'
import FeedbackList from './FeedbackList.jsx'
import ScoreCards from './ScoreCards.jsx'

export default function ResultsScreen({ result, coaching, poses, videos, text, onFlag, busy }) {
  const [current, setCurrent] = useState(null)
  const [seek, setSeek] = useState(null)
  const [flagging, setFlagging] = useState(false)
  const [length, setLength] = useState(4)
  const [selection, setSelection] = useState(null)
  const counts = result.counts
  const offset = result.timing_basis.rehearsal_offset_sec || 0
  const total = counts.length

  const goTo = (c) => {
    setCurrent(c.count)
    setSeek({ t: c.ref_start_sec, nonce: Math.random() })
  }
  const onCount = (c) => {
    if (flagging) {
      const start = Math.min(c.count, Math.max(1, total - length + 1))
      setSelection({ start, end: start + length - 1 })
      setFlagging(false)
    }
    goTo(c)
  }
  const highlight = useMemo(() => {
    const c = counts.find((x) => x.count === current)
    return c ? c.issues.filter((i) => i.type === 'posture').map((i) => i.learner_joint) : []
  }, [counts, current])

  return (
    <div className="results">
      <ScoreCards summary={result.summary} timingBasis={result.timing_basis} text={text} />
      {result.mirror.detected && <p className="notice">{text.mirrored}</p>}
      {result.summary.counts_low_confidence > 0 && <p className="notice">{text.lowConfidenceCounts(result.summary.counts_low_confidence)}</p>}

      <DualPlayer
        reference={{ pose: poses.reference, videoUrl: videos?.reference }}
        rehearsal={{ pose: poses.rehearsal, videoUrl: videos?.rehearsal }}
        offsetSec={offset}
        seek={seek}
        highlightJoints={highlight}
        mirrored={result.mirror.detected}
        text={text}
      />

      <section className="card">
        <h3>{text.timeline}</h3>
        <p className="hint">{text.timelineHelp}</p>
        <CountTimeline counts={counts} selected={current} flagging={flagging} selection={selection} onCount={onCount} text={text} />
        <div className="flag-row">
          <button type="button" className={`btn ${flagging ? 'primary' : 'secondary'}`} aria-pressed={flagging} onClick={() => setFlagging(!flagging)}>
            {flagging ? text.flagging : text.flagMode}
          </button>
          <label className="field inline">
            <span>{text.sectionLength}</span>
            <select value={length} onChange={(e) => { setLength(Number(e.target.value)); setSelection(null) }}>
              {[2, 4, 8].map((n) => <option key={n} value={n}>{n} {text.counts}</option>)}
            </select>
          </label>
          <button type="button" className="btn primary" disabled={!selection || busy} onClick={() => onFlag(selection.start, selection.end)}>
            {text.findEasier}{selection ? ` (${selection.start}-${selection.end})` : ''}
          </button>
        </div>
      </section>

      <FeedbackList coaching={coaching} text={text} onCount={(n) => { const c = counts.find((x) => x.count === n); if (c) goTo(c) }} />

      {result.warnings?.length > 0 && (
        <section className="card warnings">
          <h3>{text.warnings}</h3>
          <ul>{result.warnings.map((w) => <li key={w}>{w}</li>)}</ul>
        </section>
      )}
    </div>
  )
}
