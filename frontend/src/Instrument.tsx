import { useLayoutEffect, useRef, useSyncExternalStore } from 'react'
import type { KeyLights } from './visual/keyLights'
import type { KeySelection } from './selection'
import { KEYS } from './piano'

/** An orthographic view of the same physical key geometry used by the UI. */
export function Instrument({
  selection,
  octave,
  lights: source,
}: {
  selection: KeySelection
  lights: KeyLights
  octave: number
}) {
  const selected=useSyncExternalStore(selection.subscribe, selection.getSnapshot)
  const ref = useRef<HTMLCanvasElement>(null)
  const lights = useSyncExternalStore(source.subscribe, source.getSnapshot)
  useLayoutEffect(() => {
    const canvas = ref.current
    if (!canvas) return
    function paint() {
      if (!canvas) return
      const rect = canvas.getBoundingClientRect()
      const ratio = Math.min(devicePixelRatio || 1, 2)
      if (canvas.width !== Math.round(rect.width * ratio)) canvas.width = Math.round(rect.width * ratio)
      if (canvas.height !== Math.round(rect.height * ratio)) canvas.height = Math.round(rect.height * ratio)
      const ctx = canvas.getContext('2d')
      if (!ctx || !rect.width || !rect.height) return
      ctx.resetTransform()
      ctx.clearRect(0, 0, canvas.width, canvas.height)
      const s = Math.min(rect.width / 620, rect.height / 205)
      ctx.setTransform(
        s * ratio,
        0,
        0,
        s * ratio,
        (ratio * (rect.width - 620 * s)) / 2,
        (ratio * (rect.height - 205 * s)) / 2,
      )
      const pt = (x: number, y: number, z: number) =>
        [71 + x * 8.65 + y * 4.5, 163 - x * 1.42 - y * 4.5 - z * 3.1] as const
      type Vertex = [number, number, number]
      function face(points: Vertex[], color: string, edge?: string) {
        if (!ctx) return
        ctx.beginPath()
        points.forEach(([x, y, z], i) => {
          const [u, v] = pt(x, y, z)
          if (i === 0) ctx.moveTo(u, v)
          else ctx.lineTo(u, v)
        })
        ctx.closePath()
        ctx.fillStyle = color
        ctx.fill()
        if (edge) {
          ctx.strokeStyle = edge
          ctx.lineWidth = 0.7
          ctx.stroke()
        }
      }
      function block(
        x: number,
        y: number,
        z: number,
        w: number,
        d: number,
        h: number,
        top: string,
        front: string,
        side: string,
      ) {
        face(
          [
            [x, y, z],
            [x + w, y, z],
            [x + w, y, z + h],
            [x, y, z + h],
          ],
          front,
        )
        face(
          [
            [x, y, z],
            [x, y + d, z],
            [x, y + d, z + h],
            [x, y, z + h],
          ],
          side,
        )
        face(
          [
            [x, y, z + h],
            [x + w, y, z + h],
            [x + w, y + d, z + h],
            [x, y + d, z + h],
          ],
          top,
        )
      }
      // The grid follows the same projection as the keybed.
      ctx.lineWidth = 0.7
      for (let x = -18; x < 76; x += 3) {
        ctx.beginPath()
        ctx.moveTo(...pt(x, -15, -4))
        ctx.lineTo(...pt(x, 40, -4))
        ctx.strokeStyle = 'rgba(141,128,230,.115)'
        ctx.stroke()
      }
      for (let y = -14; y < 42; y += 3) {
        ctx.beginPath()
        ctx.moveTo(...pt(-28, y, -4))
        ctx.lineTo(...pt(76, y, -4))
        ctx.stroke()
      }
      ctx.shadowColor = '#8974fa'
      ctx.shadowBlur = 13
      block(-1.2, -0.7, -1.7, 54.4, 9.5, 1.0, '#68638d', '#423a67', '#38324d')
      ctx.shadowBlur = 0
      block(-1.2, -0.7, -0.7, 54.4, 9.5, 1.25, '#343345', '#26243a', '#403a57')
      block(-1.2, 6.9, 0.5, 54.4, 1.9, 0.55, '#615c78', '#292634', '#444054')
      const naturals = KEYS.filter((k) => !k.black)
      const sharps = KEYS.filter((k) => k.black)
      for (const key of [...naturals.reverse(), ...sharps.reverse()]) {
        const focus = key.midi === selected
        const tinted = key.octave === octave
        const state = lights[key.midi - 21]
        const pressed = state & 3
        const light = ['','#808dff','#ffb457','#df9aff'][pressed] || (state & 4 ? '#96b7b7' : '')
        const top = light || (focus
          ? '#8af4ee'
          : key.black
            ? tinted
              ? '#6255aa'
              : '#353342'
            : tinted
              ? '#b7a6ff'
              : '#d5d1e3')
        const front = focus
          ? '#4ffaa9'
          : key.black
            ? '#1b1a26'
            : tinted
              ? '#8176c3'
              : '#8d889e'
        block(
          key.x,
          key.black ? 3.2 : 0,
          (key.black ? 0.99 : 0.55) - (pressed ? 0.42 : 0),
          key.width - 0.055,
          key.black ? 3.7 : 6.9,
          key.black ? 0.95 : 0.45,
          top,
          front,
          key.black ? '#14131c' : '#777184',
        )
      }
      block(-1.2, -0.15, 0.55, 1, 7.05, 0.65, '#706a88', '#3f394e', '#3c384c')
      block(52.15, -0.15, 0.55, 1, 7.05, 0.65, '#706a88', '#3f394e', '#3c384c')
      // Range annotation extended beyond the keyboard.
      ctx.strokeStyle = '#736e94'
      ctx.lineWidth = 0.7
      ctx.beginPath()
      ctx.moveTo(...pt(0, -2.7, 0))
      ctx.lineTo(...pt(0, -3.8, 0))
      ctx.lineTo(...pt(52, -3.8, 0))
      ctx.lineTo(...pt(52, -2.7, 0))
      ctx.stroke()
      ctx.fillStyle = '#a6a1c0'
      ctx.font = '10px monospace'
      ctx.fillText('A0', ...pt(-1, -6.5, 0))
      ctx.fillText('C8', ...pt(51, -6.5, 0))
    }
    const observer = new ResizeObserver(paint)
    observer.observe(canvas)
    paint()
    return () => observer.disconnect()
  }, [selected, octave, lights])
  return <canvas className="instrument-art" ref={ref} aria-hidden="true" />
}
