import { useEffect, useRef, useState } from 'react'
import { JOINT_LANDMARKS } from '../lib/pose.js'
import SkeletonCanvas from './SkeletonCanvas.jsx'

// Reference and rehearsal side by side, kept in step.
// Reference time drives everything; rehearsal time = reference time + offset.
// With videos, the skeleton is drawn over each video. Without videos (sample
// data), only the skeletons are shown on a virtual clock.
export default function DualPlayer({ reference, rehearsal, offsetSec = 0, seek, highlightJoints = [], text, mirrored }) {
  const refVideo = useRef(null)
  const rehVideo = useRef(null)
  const [time, setTime] = useState(0)
  const [playing, setPlaying] = useState(false)
  const hasVideo = Boolean(reference.videoUrl && rehearsal.videoUrl)
  const duration = reference.pose?.frames?.at(-1)?.t ?? 0
  const highlight = highlightJoints.flatMap((j) => JOINT_LANDMARKS[j] || [])

  // External seek requests (clicking a count).
  useEffect(() => {
    if (!seek) return
    setTime(seek.t)
    if (hasVideo) {
      refVideo.current.currentTime = seek.t
      rehVideo.current.currentTime = Math.max(0, seek.t + offsetSec)
    }
  }, [seek, hasVideo, offsetSec])

  // Clock: read the reference video, or advance a virtual clock.
  useEffect(() => {
    if (!playing) return
    let raf
    let last = performance.now()
    const tick = (now) => {
      if (hasVideo) {
        const t = refVideo.current.currentTime
        setTime(t)
        const target = t + offsetSec
        if (Math.abs(rehVideo.current.currentTime - target) > 0.15) rehVideo.current.currentTime = Math.max(0, target)
        if (refVideo.current.ended) setPlaying(false)
      } else {
        setTime((t) => {
          const next = t + (now - last) / 1000
          if (next >= duration) {
            setPlaying(false)
            return duration
          }
          return next
        })
      }
      last = now
      raf = requestAnimationFrame(tick)
    }
    raf = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(raf)
  }, [playing, hasVideo, offsetSec, duration])

  const toggle = () => {
    if (hasVideo) {
      if (playing) {
        refVideo.current.pause()
        rehVideo.current.pause()
      } else {
        rehVideo.current.currentTime = Math.max(0, refVideo.current.currentTime + offsetSec)
        refVideo.current.play()
        rehVideo.current.play()
      }
    } else if (!playing && time >= duration) {
      setTime(0)
    }
    setPlaying(!playing)
  }

  const panel = (side, data, t, videoRef, label) => (
    <figure className="panel">
      <div className="stage">
        {hasVideo && <video ref={videoRef} src={data.videoUrl} playsInline muted={side === 'reh'} preload="auto" aria-label={label} />}
        <SkeletonCanvas frames={data.pose?.frames || []} time={t} srcW={data.pose?.width} srcH={data.pose?.height}
          overlay={hasVideo} highlight={side === 'reh' ? highlight : []} color={side === 'reh' ? '#F2A93B' : '#7FD1C7'}
          label={`${label} skeleton`} />
      </div>
      <figcaption>{label}{side === 'reh' && mirrored ? ' (mirrored)' : ''}</figcaption>
    </figure>
  )

  return (
    <section className="dual-player" aria-label="Video comparison">
      <div className="panels">
        {panel('ref', reference, time, refVideo, text.reference)}
        {panel('reh', rehearsal, time + offsetSec, rehVideo, text.you)}
      </div>
      <div className="player-controls">
        <button type="button" className="btn secondary" onClick={toggle}>{playing ? text.pause : text.play}</button>
        <span className="time" aria-live="off">{time.toFixed(1)} s</span>
      </div>
    </section>
  )
}
