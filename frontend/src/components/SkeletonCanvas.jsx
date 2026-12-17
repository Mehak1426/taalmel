import { useEffect, useRef } from 'react'
import { containBox, drawSkeleton, frameIndexAt } from '../lib/pose.js'

// Draws the pose frame closest to `time` on a canvas.
// space="image": pose-file landmarks (0..1 of a srcW x srcH video), drawn to
// match a video shown with object-fit: contain. space="torso": adaptation
// preview landmarks (torso units).
export default function SkeletonCanvas({ frames, time, space = 'image', srcW = 720, srcH = 1280, highlight = [], color, overlay = false, label }) {
  const ref = useRef(null)
  useEffect(() => {
    const canvas = ref.current
    if (!canvas) return
    const dpr = window.devicePixelRatio || 1
    const w = canvas.clientWidth || 240
    const h = canvas.clientHeight || 360
    if (canvas.width !== Math.round(w * dpr)) canvas.width = Math.round(w * dpr)
    if (canvas.height !== Math.round(h * dpr)) canvas.height = Math.round(h * dpr)
    const ctx = canvas.getContext?.('2d')
    if (!ctx) return // jsdom in tests
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
    ctx.clearRect(0, 0, w, h)
    const i = frameIndexAt(frames, time)
    if (i < 0) return
    const box = space === 'image' ? containBox(srcW, srcH, w, h) : { x: 0, y: 0, w, h }
    drawSkeleton(ctx, frames[i].landmarks, space, box, { color, lineWidth: overlay ? 4 : 5, highlight })
  }, [frames, time, space, srcW, srcH, highlight, color, overlay])
  return <canvas ref={ref} className={overlay ? 'skeleton overlay' : 'skeleton'} role="img" aria-label={label} />
}
