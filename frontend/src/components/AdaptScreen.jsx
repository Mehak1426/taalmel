import LoopingPreview from './LoopingPreview.jsx'

export default function AdaptScreen({ adaptation, lang, text, decision, onDecision, onPractice, onBack, busy }) {
  const seg = adaptation.segment
  const sel = adaptation.selected
  const reduceMotion = typeof window !== 'undefined' && window.matchMedia?.('(prefers-reduced-motion: reduce)').matches
  const exp = adaptation.explanation
  const summary = exp && exp.language === lang ? exp.summary : sel?.description?.[lang] || sel?.description?.en
  const steps = sel ? (sel.coaching[lang] || sel.coaching.en) : []

  return (
    <div className="adapt">
      <button type="button" className="link back" onClick={onBack}>← {text.back}</button>
      <h2>{text.adaptTitle(seg.start_count, seg.end_count)}</h2>
      {seg.features.reasons?.length > 0 && (
        <p className="muted">{text.whyHard}: {seg.features.reasons.join(', ')}</p>
      )}

      {!sel ? (
        <section className="card">
          <h3>{text.noMatch}</h3>
          <p>{exp?.summary || adaptation.no_match_reason}</p>
        </section>
      ) : (
        <>
          <LoopingPreview preview={adaptation.preview} startCount={seg.start_count} text={text} reduceMotion={reduceMotion} />
          <section className="card">
            <h3 lang={lang}>{sel.name[lang] || sel.name.en}</h3>
            <p lang={lang}>{summary}</p>
            <h4>{text.steps}</h4>
            <ol className="move-steps" lang={lang}>
              {steps.map((s, i) => <li key={i}><strong>{text.beat} {seg.start_count + i}</strong> {s}</li>)}
            </ol>
            <p className="source-note">{exp?.source === 'bedrock' ? text.sourceBedrock : text.sourceTemplate}</p>
          </section>

          {decision === 'proposed' && (
            <div className="decision-row">
              <button type="button" className="btn primary" disabled={busy} onClick={() => onDecision('accept')}>{text.accept}</button>
              <button type="button" className="btn secondary" disabled={busy} onClick={() => onDecision('keep_original')}>{text.keepOriginal}</button>
            </div>
          )}
          {decision === 'accepted' && (
            <div className="notice success">
              <p>{text.accepted}</p>
              <button type="button" className="btn primary" onClick={onPractice}>{text.practiseAgain}</button>
            </div>
          )}
          {decision === 'kept_original' && <p className="notice">{text.kept}</p>}

          <details className="card">
            <summary>{text.candidates}</summary>
            <ul className="candidates">
              {adaptation.candidates.map((c) => (
                <li key={c.move_id}><strong>{c.name[lang] || c.name.en}</strong> - {c.reasons.join(', ')}</li>
              ))}
              {adaptation.rejected?.map((r) => (
                <li key={r.move_id} className="muted">{r.move_id}: {r.reasons.join(', ')}</li>
              ))}
            </ul>
          </details>
        </>
      )}
    </div>
  )
}
