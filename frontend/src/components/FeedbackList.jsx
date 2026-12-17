export default function FeedbackList({ coaching, onCount, text }) {
  if (!coaching) return <p className="muted">…</p>
  const fromBedrock = coaching.source === 'bedrock'
  return (
    <section className="feedback" aria-label={text.feedback}>
      <h3>{text.feedback}</h3>
      <p className="coach-summary" lang={coaching.language}>{coaching.summary}</p>
      {coaching.notes.length === 0 ? (
        <p className="muted">{text.noIssues}</p>
      ) : (
        <ol className="notes" lang={coaching.language}>
          {coaching.notes.map((n) => (
            <li key={n.count}>
              <button type="button" className="link" onClick={() => onCount?.(n.count)}>{n.text}</button>
            </li>
          ))}
        </ol>
      )}
      <p className="source-note">
        {fromBedrock ? text.sourceBedrock : text.sourceTemplate}
        {!fromBedrock && coaching.fallback_reason && coaching.fallback_reason !== 'bedrock_disabled' && coaching.fallback_reason !== 'sample_mode'
          ? ` (${coaching.fallback_reason})` : ''}
      </p>
    </section>
  )
}
