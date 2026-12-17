const ORDER = ['extracting_reference', 'extracting_rehearsal', 'uploading', 'queued', 'running', 'completed']

export default function ProcessingScreen({ stage, progress, text, onCancel, steps = ORDER }) {
  const current = steps.indexOf(stage)
  return (
    <div className="card processing" aria-busy="true">
      <ol className="steps">
        {steps.map((s, i) => (
          <li key={s} className={i < current ? 'done' : i === current ? 'active' : ''}>
            {text.stages[s]}
            {i === current && progress !== null && progress !== undefined ? ` · ${Math.round(progress * 100)}%` : ''}
          </li>
        ))}
      </ol>
      <p className="sr-only" aria-live="polite">{text.stages[stage]}</p>
      <button type="button" className="btn secondary" onClick={onCancel}>{text.cancel}</button>
    </div>
  )
}
