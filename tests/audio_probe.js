// E2E instrumentation only: observe real production AudioContexts and PCM output.
window.__audioProbe = { contexts: [], starts: 0, scheduled: [] }
const NativeAudioContext = window.AudioContext
window.AudioContext = class extends NativeAudioContext {
  constructor(...args) {
    super(...args)
    const analyser = this.createAnalyser()
    analyser.fftSize = 2048
    const createGain = this.createGain.bind(this)
    let first = true
    this.createGain = () => {
      const gain = createGain()
      if (first) {
        gain.connect(analyser)
        first = false
      }
      return gain
    }
    const createSource = this.createBufferSource.bind(this)
    this.createBufferSource = () => {
      const source = createSource()
      const start = source.start.bind(source)
      source.start = (...params) => { window.__audioProbe.starts++; window.__audioProbe.scheduled.push(params[0] ?? this.currentTime); start(...params) }
      return source
    }
    window.__audioProbe.contexts.push({ context: this, analyser })
  }
}
window.__audioRms = () => {
  const probe = window.__audioProbe.contexts.at(-1)
  if (!probe) return 0
  const values = new Float32Array(probe.analyser.fftSize)
  probe.analyser.getFloatTimeDomainData(values)
  return Math.sqrt(values.reduce((sum, value) => sum + value * value, 0) / values.length)
}
