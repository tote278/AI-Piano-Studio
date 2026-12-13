import { useLayoutEffect, useRef } from 'react'
import type { RefObject } from 'react'
import type { MidiTransport } from '../midi/transport'
import { KEYS, byMidi } from '../piano'
import { barRect } from './score'
import type { ScoreView, View } from './score'

type Props = {
  transport: MidiTransport
  score: ScoreView
  view: View
  unit: number
  scroller: RefObject<HTMLDivElement | null>
  names: boolean
  label: string
}
export function FallingNotes({transport, score, view, unit, scroller, names, label}: Props) {
  const ref = useRef<HTMLCanvasElement>(null)
  useLayoutEffect(() => {
    const canvas = ref.current, scroll = scroller.current
    const ctx = canvas?.getContext('2d')
    if (!ctx || !canvas || !scroll) return
    let frame = 0
    const invalidate = () => { if (!frame) frame = requestAnimationFrame(draw) }
    function draw() {
      frame = 0
      if (!ctx || !canvas || !scroll) return
      const w = scroll.clientWidth, h = canvas.clientHeight
      if (!w || !h) return
      const ratio = Math.min(window.devicePixelRatio || 1, 2)
      if (canvas.width !== Math.round(w * ratio)) canvas.width = Math.round(w * ratio)
      if (canvas.height !== Math.round(h * ratio)) canvas.height = Math.round(h * ratio)
      ctx.setTransform(ratio, 0, 0, ratio, 0, 0)
      ctx.clearRect(0, 0, w, h)
      const x = scroll.scrollLeft, position = transport.position(), state = transport.getSnapshot()
      const ahead = view.ahead
      for (const key of KEYS) {
        const left = key.x * unit - x
        if (key.black || left > w || left + unit < 0) continue
        ctx.fillStyle = key.name.startsWith('C') ? '#35394c' : '#252a35'
        ctx.fillRect(Math.round(left), 0, 1, h)
      }
      if (view.grid) {
        const step = ahead > 5 ? 1 : 0.5
        ctx.font = '10px monospace'
        for (let t = Math.ceil(position / step) * step; t <= position + ahead; t += step) {
          const y = h - (t - position) * h / ahead
          ctx.fillStyle = '#323846'
          ctx.fillRect(0, Math.round(y), w, 1)
          ctx.fillStyle = '#8992a6'
          ctx.fillText(t.toFixed(1) + ' s', 5, y - 3)
        }
      }
      score.visible(position, position + ahead, state.transpose, x / unit, (x + w) / unit, view, (note, pitch, hand) => {
        const r = barRect(pitch, unit, x, h, position, ahead, note)
        const top = Math.max(0, r.top), bottom = Math.min(h, r.bottom)
        if (bottom <= top) return
        ctx.fillStyle = view[hand]
        ctx.fillRect(r.x, top, r.width, bottom - top)
        if (names && r.width > 22 && bottom - top > 16) {
          ctx.fillStyle = '#101722'
          ctx.font = '600 10px monospace'
          ctx.fillText(byMidi(pitch).name, r.x + 3, bottom - 4)
        }
      })
      ctx.fillStyle = '#ede2b5'
      ctx.fillRect(0, h - 1, w, 1)
      if (state.state === 'playing') invalidate()
    }
    const resize = new ResizeObserver(invalidate)
    resize.observe(canvas)
    resize.observe(scroll)
    scroll.addEventListener('scroll', invalidate, {passive: true})
    const unsubscribe = transport.subscribe(invalidate)
    // The keyboard finishes centering its scroller in the parent layout effect.
    // Sample the final geometry before paint, including on the first song frame.
    invalidate()
    return () => {
      cancelAnimationFrame(frame)
      resize.disconnect()
      unsubscribe()
      scroll.removeEventListener('scroll', invalidate)
    }
  }, [transport, score, view, unit, scroller, names])
  return <canvas ref={ref} className="falling-canvas" aria-label={label} style={{height: view.height}} />
}
