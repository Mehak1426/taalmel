import { countState } from '../lib/pose.js'

// One button per musical count, coloured by what was found there.
export default function CountTimeline({ counts, selected, flagging, selection, onCount, text }) {
  const inSelection = (n) => selection && n >= selection.start && n <= selection.end
  return (
    <div>
      <div className="timeline" role="group" aria-label={text.timeline}>
        {counts.map((c) => {
          const state = countState(c)
          return (
            <button
              key={c.count}
              type="button"
              className={`count ${state}${selected === c.count ? ' current' : ''}${inSelection(c.count) ? ' flagged' : ''}${flagging ? ' picking' : ''}`}
              aria-pressed={selected === c.count}
              aria-label={`${text.beat} ${c.count}: ${text.legend[state]}`}
              onClick={() => onCount(c)}
            >
              {c.count}
            </button>
          )
        })}
      </div>
      <ul className="legend" aria-hidden="true">
        {Object.entries(text.legend).map(([k, v]) => (
          <li key={k}><span className={`swatch ${k}`} />{v}</li>
        ))}
      </ul>
    </div>
  )
}
