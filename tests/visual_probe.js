// Observe calls on the real CanvasRenderingContext2D. No changes to transport,
// renderer, sampler or clocks. Only attached for visual integration tests.
window.__roll = { frames: [], limit: 600 }
const nativeRect = CanvasRenderingContext2D.prototype.fillRect
const nativeClear = CanvasRenderingContext2D.prototype.clearRect
let bars = [], audioAtFrameStart = 0
CanvasRenderingContext2D.prototype.clearRect = function (...args) {
  if (this.canvas.matches('.falling-canvas')) {
    bars = []
    audioAtFrameStart = window.__audioProbe.contexts.at(-1)?.context.currentTime ?? 0
  }
  return nativeClear.apply(this, args)
}
CanvasRenderingContext2D.prototype.fillRect = function (x, y, w, h) {
  const result = nativeRect.call(this, x, y, w, h)
  if (!this.canvas.matches('.falling-canvas')) return result
  const color = this.fillStyle
  if (color === '#60a9ff' || color === '#69dfab') bars.push({x, y, w, h, color})
  if (color === '#ede2b5') {
    const frames = window.__roll.frames
    const ctx = window.__audioProbe.contexts.at(-1)?.context
    frames.push({wall: performance.now(), audio: ctx?.currentTime ?? 0, audioAtFrameStart, height: y + 1, bars})
    if (frames.length > window.__roll.limit) frames.shift()
  }
  return result
}

window.__keyChanges = []
new MutationObserver(records => {
  for (const {target} of records) {
    if (target.matches('[data-midi="60"]')) {
      window.__keyChanges.push({audio: window.__audioProbe.contexts.at(-1)?.context.currentTime ?? 0,
        down: target.classList.contains('playback'), pedal: target.classList.contains('sustained')})
    }
  }
}).observe(document.documentElement, {subtree:true, attributes:true, attributeFilter:['class']})
