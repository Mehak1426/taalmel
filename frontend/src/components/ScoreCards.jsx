const fmt = (v) => (v === null || v === undefined ? null : Math.round(v))

export default function ScoreCards({ summary, timingBasis, text }) {
  const cards = [
    { key: 'posture', label: text.posture, value: fmt(summary.posture_score) },
    { key: 'timing', label: text.timing, value: fmt(summary.timing_score), reason: !timingBasis.timing_available ? timingBasis.reason : null },
    { key: 'overall', label: text.overall, value: fmt(summary.overall_score) },
  ]
  return (
    <div className="scores" role="list">
      {cards.map((c) => (
        <div key={c.key} className={`score-card ${c.key}`} role="listitem">
          <div className="score-label">{c.label}</div>
          {c.value === null ? (
            <div className="score-value muted" title={c.reason || ''}>{text.notMeasured}</div>
          ) : (
            <div className="score-value">{c.value}<span>/100</span></div>
          )}
          {c.reason && <p className="score-reason">{c.reason}</p>}
        </div>
      ))}
    </div>
  )
}
