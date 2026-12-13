import { useEffect, useMemo, useRef, useState } from 'react'
import type { KeyboardEvent, PointerEvent } from 'react'
import {RollIndex} from './viewport'
import { byMidi } from '../piano'
import type { EditNote } from './engine'

export type RollPoint = { tick: number; pitch: number }
type Props = {
  vi: boolean; ppq: number; notes: readonly EditNote[]; selected: ReadonlySet<string>
  cursor: RollPoint; zoom: number; endTick: number; drawing: boolean
  onSelect: (ids: Set<string>) => void; onCursor: (point: RollPoint) => void
  snap: (tick: number) => number; onAdd: (point: RollPoint) => void
  onDrag: (ids: ReadonlySet<string>, ticks: number, semitones: number, resize: boolean) => void
  onKey: (event: KeyboardEvent) => void
}
type Gesture = {
  x: number; y: number; tick: number; pitch: number; ids: Set<string>
  resize: boolean; endTick: number; marquee: boolean; additive: boolean; moved: boolean; dt: number; dp: number
}
const row = 17, gutter = 49, ruler = 25
const clamp = (n: number, a: number, b: number) => Math.max(a, Math.min(b, n))

export function ArrangementRoll({vi, ppq, notes, selected, cursor, zoom, endTick, drawing, onSelect,
  onCursor, snap, onAdd, onDrag, onKey}: Props) {
  const viewport = useRef<HTMLDivElement>(null), gesture = useRef<Gesture | null>(null)
  const [view, setView] = useState({left: 0, top: 0, w: 900, h: 360})
  const [box, setBox] = useState<{left: number; top: number; width: number; height: number} | null>(null)
  const [ghost, setGhost] = useState<{ids: ReadonlySet<string>; dt: number; dp: number; resize: boolean} | null>(null)
  const scale = zoom / ppq
  const lastTick = useMemo(() => notes.reduce((n, item) => Math.max(n, item.endTick), endTick), [notes, endTick])
  const width = Math.max(view.w, gutter + (Math.max(lastTick, cursor.tick) + ppq * 6) * scale)
  const sync = () => {
    const e = viewport.current
    if (e) setView({left: e.scrollLeft, top: e.scrollTop, w: e.clientWidth, h: e.clientHeight})
  }
  useEffect(() => {
    const e = viewport.current
    if (!e) return
    const observer = new ResizeObserver(sync)
    observer.observe(e)
    return () => observer.disconnect()
  }, [])
  const firstPitch = useRef(notes[0]?.pitch ?? 60)
  useEffect(() => {
    const e = viewport.current
    if (e) e.scrollTop = clamp((108 - firstPitch.current) * row - e.clientHeight * .48, 0, row * 88)
  }, [])
  const index = useMemo(()=>new RollIndex(notes),[notes])
  const visible = useMemo(()=>{
    const high=108-Math.floor((view.top-ruler)/row)
    const low=108-Math.floor((view.top+view.h-ruler+row)/row)
    const shown=index.visible((view.left-gutter)/scale,(view.left+view.w+12-gutter)/scale,low,high)
    if(!ghost)return shown
    const included=new Set(shown.map(n=>n.id))
    for(const id of ghost.ids){
      const note=index.byId.get(id)
      if(note&&!included.has(id))shown.push(note)
    }
    return shown
  },[index,view,scale,ghost])
  const firstBeat = Math.max(0, Math.floor((view.left - gutter) / zoom))
  const beats = Array.from({length: Math.ceil(view.w / zoom) + 3}, (_, i) => i + firstBeat)
  const pos = (e: PointerEvent) => {
    const v = viewport.current!, r = v.getBoundingClientRect()
    const x = clamp(e.clientX - r.left + v.scrollLeft, gutter, width)
    const y = clamp(e.clientY - r.top + v.scrollTop, ruler, ruler + 88 * row - 1)
    return { x, y, tick: Math.max(0, Math.round((x - gutter) / scale)), pitch: 108 - Math.floor((y - ruler) / row) }
  }
  function down(e: PointerEvent<HTMLDivElement>) {
    if (e.button !== 0 || !(e.target instanceof Element) || e.target.closest('[data-axis]')) return
    const p = pos(e), noteId = e.target.closest<HTMLElement>('[data-note-id]')?.dataset.noteId
    const n = noteId ? index.byId.get(noteId) : undefined
    const add = e.ctrlKey || e.metaKey || e.shiftKey
    const chosen = new Set(add || (n && selected.has(n.id)) ? selected : [])
    if (n) {
      if (add && chosen.has(n.id)) chosen.delete(n.id)
      else chosen.add(n.id)
    } else if (drawing) {
      onAdd({tick: snap(p.tick), pitch: p.pitch}); return
    }
    viewport.current?.focus({preventScroll:true})
    onSelect(chosen)
    onCursor(n ? {tick: n.tick, pitch: n.pitch} : {tick: snap(p.tick), pitch: p.pitch})
    gesture.current = {...p, tick: n?.tick ?? p.tick, pitch: n?.pitch ?? p.pitch, ids: chosen,
      resize: !!e.target.closest('[data-resize]'), endTick:n?.endTick??p.tick, marquee: !n, additive: add, moved: false, dt: 0, dp: 0}
    e.currentTarget.setPointerCapture(e.pointerId)
  }
  function move(e: PointerEvent<HTMLDivElement>) {
    const g = gesture.current
    if (!g) return
    const p = pos(e)
    if (!g.moved && Math.abs(p.x - g.x) + Math.abs(p.y - g.y) < 4) return
    g.moved = true
    if (g.marquee) {
      setBox({left: Math.min(g.x,p.x), top: Math.min(g.y,p.y), width: Math.abs(g.x-p.x), height: Math.abs(g.y-p.y)})
    } else {
      const delta = Math.round((p.x - g.x) / scale)
      const origin = g.resize ? g.endTick : g.tick
      g.dt = delta === 0 ? 0 : snap(origin + delta) - origin
      g.dp = g.resize ? 0 : Math.round((g.y - p.y) / row)
      setGhost({ids: g.ids, dt: g.dt, dp: g.dp, resize: g.resize})
    }
  }
  function finish(e: PointerEvent<HTMLDivElement>, cancel: boolean) {
    const g = gesture.current
    if (!g) return
    if (!cancel && g.moved && g.marquee) {
      const p = pos(e), ids = new Set(g.additive ? g.ids : [])
      const lo = Math.min(g.tick,p.tick), hi = Math.max(g.tick,p.tick)
      for (const n of notes) if (n.tick <= hi && n.endTick >= lo &&
        n.pitch >= Math.min(g.pitch,p.pitch) && n.pitch <= Math.max(g.pitch,p.pitch)) ids.add(n.id)
      onSelect(ids)
    } else if (!cancel && g.moved) onDrag(g.ids, g.dt, g.dp, g.resize)
    gesture.current = null; setGhost(null); setBox(null)
    if (e.currentTarget.hasPointerCapture(e.pointerId)) e.currentTarget.releasePointerCapture(e.pointerId)
  }
  return <div className="arr-roll" tabIndex={0} role="region" data-testid="arrangement-roll"
    aria-label={vi ? 'Piano roll có thể chỉnh sửa' : 'Editable piano roll'} ref={viewport} onKeyDown={onKey} onScroll={sync}>
    <div className={'arr-roll-space' + (drawing ? ' draw' : '')} style={{width, height: ruler + row * 88}}
      onPointerDown={down} onPointerMove={move} onPointerUp={e=>finish(e,false)} onPointerCancel={e=>finish(e,true)}>
      <div className="arr-ruler" data-axis="true" style={{height:ruler}}>
        {beats.map(b=><span key={b} style={{left:gutter+b*zoom}}>{b+1}</span>)}
      </div>
      <div className="arr-key-strip" data-axis="true" style={{width:gutter}}>
        {Array.from({length:88},(_,i)=>{const key=byMidi(108-i);return <div key={i} className={key.black?'black':''} style={{height:row}}>{key.name}</div>})}
      </div>
      {beats.map(b=><i className="arr-gridline" key={b} style={{left:gutter+b*zoom, top:ruler}} />)}
      <div className="arr-cursor" style={{left:gutter+cursor.tick*scale,top:ruler}}/>
      {visible.map(n => {
        const moving=ghost?.ids.has(n.id) ? ghost : undefined, shift=moving?.dt??0
        const tick=Math.max(0,n.tick+(moving?.resize?0:shift)), end=Math.max(tick+1,n.endTick+shift)
        const pitch=clamp(n.pitch+(moving?.dp??0),21,108)
        if(n.pitch<21||n.pitch>108)return null
        return <div key={n.id} data-testid="arrangement-note" data-note-id={n.id}
          title={byMidi(n.pitch).name+' · '+n.tick+' → '+n.endTick+' · v'+n.velocity}
          className={'arr-note'+(selected.has(n.id)?' selected':'')+(n.track%2?' alternate':'')}
          style={{left:gutter+tick*scale, top:ruler+(108-pitch)*row+2, width:Math.max(4,(end-tick)*scale),height:row-3}}>
          {Math.max(0,(end-tick)*scale)>32 && <span>{byMidi(pitch).name}</span>}<i data-resize="true" /></div>
      })}
      {box && <div className="arr-marquee" style={box}/>}
    </div>
  </div>
}

