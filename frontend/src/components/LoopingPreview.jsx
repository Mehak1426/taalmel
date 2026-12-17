import { useEffect, useState } from 'react'
import SkeletonCanvas from './SkeletonCanvas.jsx'

// Loops the original and the alternative skeletons together, with a big
// count number so the learner can see both fit the same beats.
export default function LoopingPreview({ preview, startCount, text, reduceMotion }) {
  const duration = preview.alternative_frames.at(-1).t
  const [time, setTime] = useState(0)
  const [playing, setPlaying] = useState(!reduceMotion)
  useEffect(() => {
    if (!playing) return
    let raf
    let last = performance.now()
    const tick = (now) => {
      setTime((t) => (t + (now - last) / 1000) % (duration + 0.4))
      last = now
      raf = requestAnimationFrame(tick)
    }
    raf = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(raf)
  }, [playing, duration])
  const beats = preview.beat_times_sec
  let beat = beats.findIndex((b, i) => i < beats.length - 1 && time >= b && time < beats[i + 1])
  if (beat < 0) beat = beats.length - 2
  return (
    <div className="looping-preview">
      <div className="panels">
        <figure className="panel">
          <div className="stage torso"><SkeletonCanvas frames={preview.original_frames} time={time} space="torso" color="#7FD1C7" label={text.original} /></div>
          <figcaption>{text.original}</figcaption>
        </figure>
        <figure className="panel">
          <div className="stage torso"><SkeletonCanvas frames={preview.alternative_frames} time={time} space="torso" color="#F2A93B" label={text.alternative} /></div>
          <figcaption>{text.alternative}</figcaption>
        </figure>
      </div>
      <div className="player-controls">
        <button type="button" className="btn secondary" onClick={() => setPlaying(!playing)}>{playing ? text.pause : text.play}</button>
        <span className="beat-counter" aria-live="off">{text.beat} {startCount + beat}</span>
      </div>
    </div>
  )
}
