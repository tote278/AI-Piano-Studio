import {studioFetch, studioMedia} from '../studioFetch'
import { useEffect, useRef, useState, useSyncExternalStore } from 'react'
import { AudioLines, Download, Music2 } from 'lucide-react'
import {
  api,
  parseAsset,
  problem,
  upload,
  type Item,
  type Page,
} from '../library/api'
import type { Play } from '../library/MusicLibrary'
import type { MidiSong } from '../midi/types'
import type { PianoEngine } from '../audio/PianoEngine'
import { MidiTransport } from '../midi/transport'
import {
  ai,
  defaults,
  presets,
  terminal,
  type Job,
  type Result,
  type Settings,
  type Status,
} from './api'
import './transcription.css'

import type {EditSource} from '../arrangement/source'
type Props = {
  edit:(source:EditSource)=>void
  remember:(source:EditSource)=>void
  vi: boolean
  fullscreen: () => void
  full: boolean
  initial?: Item
  engine: PianoEngine
  open: (song: MidiSong, title: string, mode: Play) => Promise<void>
}
const stages: Record<string, [string, string]> = {
  queued: ['Trong hàng đợi', 'Queued'],
  preparing: ['Chuẩn bị', 'Preparing'],
  decoding: ['Giải mã', 'Decoding'],
  running: ['Nhận diện nốt', 'Detecting notes'],
  postprocessing: ['Trích xuất nốt', 'Extracting notes'],
  generating: ['Tạo MIDI', 'Generating MIDI'],
  validating: ['Kiểm tra MIDI', 'Validating MIDI'],
  completed: ['Hoàn thành', 'Completed'],
  failed: ['Thất bại', 'Failed'],
  cancelling: ['Đang hủy', 'Cancelling'],
  cancelled: ['Đã hủy', 'Cancelled'],
}
const warnings: Record<string, [string, string]> = {
  phase_cancellation: [
    'Hai kênh triệt tiêu nhau khi trộn mono.',
    'Stereo channels cancel in mono.',
  ],
  clipping: [
    'Tín hiệu chạm ngưỡng clipping.',
    'Signal reaches the clipping threshold.',
  ],
  no_notes: ['Không nhận diện được nốt.', 'No notes detected.'],
  few_notes: ['Mật độ nốt thấp.', 'Low note density.'],
  dense_notes: ['Mật độ nốt cao.', 'High note density.'],
}

export function TranscriptionStudio({ vi, initial, engine, open, edit, remember, fullscreen, full }: Props) {
  const t = (v: string, e: string) => (vi ? v : e)
  const [source, select] = useState<Item | undefined>(initial),
    [sources, setSources] = useState<Item[]>([])
  const [status, setStatus] = useState<Status>(),
    [jobs, setJobs] = useState<Job[]>([]),
    [id, setId] = useState('')
  const [settings, setSettings] = useState<Settings>({ ...defaults }),
    [mode, setMode] = useState<Play>('auto')
  const [result, setResult] = useState<Result>(),
    [message, setMessage] = useState(''),
    [error, setError] = useState(''),
    [busy, setBusy] = useState(false)
  const [preview] = useState(() => new MidiTransport(engine)),
    [now, setNow] = useState(Date.now)
  const playing = useSyncExternalStore(
    preview.subscribe,
    () => preview.getSnapshot().state,
  )
  const [revision, refresh] = useState(0)
  const file = useRef<HTMLInputElement>(null),
    audio = useRef<HTMLAudioElement>(null),
    generation = useRef(0)
  const restore = useRef(true)
  const active = jobs.find((j) => j.id === id)
  const current = active?.state
  useEffect(() => {
    let live = true
    async function read() {
      const list: Item[] = []
      for (let page = 0; live; page++) {
        const res = await api<Page>('songs?view=audio&page=' + page)
        list.push(...res.items)
        if (!res.next) break
      }
      if (live) setSources(list)
    }
    void read().catch((e) => {
      if (live) setError(String(e))
    })
    return () => {
      live = false
    }
  }, [revision])
  useEffect(() => {
    let live = true,
      timer: ReturnType<typeof setTimeout>
    async function poll() {
      try {
        const [state, list] = await Promise.all([
          ai<Status>('status'),
          ai<Job[]>('jobs'),
        ])
        if (live) {
          setStatus(state)
          setJobs(list)
          setNow(Date.now())
          if (restore.current) {
            restore.current = false
            setId(
              list.find((j) => j.source === initial?.id)?.id ||
                (!initial ? list[0]?.id : '') ||
                '',
            )
          }
        }
      } catch (e) {
        if (live) setError(String(e))
      } finally {
        if (live) timer = setTimeout(() => void poll(), 650)
      }
    }
    void poll()
    return () => {
      live = false
      clearTimeout(timer)
    }
  }, [revision, initial])
  useEffect(() => {
    setResult(undefined)
    if (current !== 'completed') return
    let live = true
    void ai<Result>('jobs/' + id + '/result')
      .then((r) => {
        if (live) setResult(r)
      })
      .catch((e) => {
        if (live) setError(String(e))
      })
    return () => {
      live = false
    }
  }, [id, current])
  useEffect(
    () => () => {
      generation.current++
      preview.dispose()
    },
    [preview],
  )
  const chosen = source ?? sources.find((s) => s.id === active?.source)
  function stop() {
    generation.current++
    audio.current?.pause()
    preview.stop()
  }
  function choose(item: Item | undefined) {
    restore.current = false
    stop()
    select(item)
    setId(jobs.find((j) => j.source === item?.id)?.id ?? '')
    setResult(undefined)
    setMessage('')
  }
  function run(action: () => Promise<void>) {
    setBusy(true)
    setError('')
    setMessage('')
    void action()
      .catch((e) => setError(problem(e, vi)))
      .finally(() => setBusy(false))
  }
  function receive(f: File | undefined) {
    if (f)
      run(async () => {
        if (!/\.(wav|mp3)$/i.test(f.name)) throw Error('format')
        const item = await upload(f, f.name)
        choose(item)
        refresh((n) => n + 1)
      })
  }
  async function jobAction(path: string, method: string, body?: unknown) {
    const j = await ai<Job>(path, method, body)
    stop()
    setJobs((old) => [j, ...old.filter((v) => v.id !== j.id)])
    setId(j.id)
    if (j.cached)
      setMessage(t('Đã dùng kết quả đã kiểm tra.', 'Reused verified result.'))
  }
  function start(force: boolean) {
    if (chosen)
      run(() =>
        jobAction('jobs', 'POST', { source: chosen.id, settings, force }),
      )
  }
  async function listen(activity: Play | 'preview' | 'edit') {
    if (!active?.output) return
    stop()
    const serial = generation.current
    await engine.unlock()
    const response = await studioFetch('/api/ai/jobs/' + active.id + '/midi')
    if (!response.ok) throw Error('result_unavailable')
    const song = await parseAsset(await response.arrayBuffer())
    if (song.fingerprint !== active.output) throw Error('output_hash')
    if (serial !== generation.current) return
    const source={song,id:active.output,title:active.title+' · AI',ai:true,register:()=>ai<Item>('jobs/'+active.id+'/save','POST')}
    remember(source)
    if(activity==='edit'){edit(source);return}
    if (activity === 'preview') {
      preview.load(song, active.title)
      await preview.play()
    } else await open(song, active.title + ' · AI', activity)
  }
  const hasResult = active?.id === id && current === 'completed' && result
  const detected = !!(hasResult && active?.output)
  const fields: [keyof Pick<Settings,"low"|"high"|"onset"|"frame"|"minimumMs"|"energyTolerance">, string, string, number, number, number][] = [
    ['onset', 'Ngưỡng onset', 'Onset threshold', 0.01, 1, 0.01],
    ['frame', 'Ngưỡng frame', 'Frame threshold', 0.01, 1, 0.01],
    [
      'minimumMs',
      'Độ dài nốt tối thiểu (ms)',
      'Minimum note (ms)',
      10,
      2500,
      0.1,
    ],
    [
      'low',
      'Tần số thấp nhất (Hz)',
      'Minimum frequency (Hz)',
      27.5,
      4186.1,
      0.1,
    ],
    [
      'high',
      'Tần số cao nhất (Hz)',
      'Maximum frequency (Hz)',
      27.5,
      4186.1,
      0.1,
    ],
  ]
  return (
    <section className="music-library ai-studio">
      <header className="library-head">
        <h1>{t('Chuyển âm thanh thành MIDI', 'Audio to MIDI')}</h1>
        <button type="button" onClick={fullscreen}>{full?t('Thoát toàn màn hình','Exit fullscreen'):t('Toàn màn hình','Fullscreen')}</button>
      </header>
      <p className="ai-limitation">{t('Kết quả AI mang tính ước lượng, có thể thiếu nốt, thừa nốt hoặc sai trường độ. Người dùng có thể chỉnh sửa MIDI trước khi luyện tập.','AI results are estimates and may include missing notes, extra notes or inaccurate durations. You can edit the MIDI before practising.')}</p>
      <div className="ai-columns">
        <section className="lib-card">
          <h2>
            <AudioLines size={19} /> {t('Âm thanh nguồn', 'Source audio')}
          </h2>
          <div
            className="ai-drop"
            onDragOver={(e) => e.preventDefault()}
            onDrop={(e) => {
              e.preventDefault()
              receive(e.dataTransfer.files[0])
            }}
          >
            <button disabled={busy} onClick={() => file.current?.click()}>
              {t('Chọn MP3 / WAV', 'Choose MP3 / WAV')}
            </button>
            <span>{t(' hoặc thả tệp vào đây', ' or drop a file here')}</span>
            <input
              ref={file}
              hidden
              type="file"
              accept=".mp3,.wav"
              onChange={(e) => {
                receive(e.target.files?.[0])
                e.target.value = ''
              }}
            />
          </div>
          <label>
            {t('Âm thanh trong thư viện', 'Library audio')}
            <select
              value={chosen?.id ?? ''}
              onChange={(e) =>
                choose(sources.find((s) => s.id === e.target.value))
              }
            >
              <option value="">{t('Chọn bản thu', 'Select recording')}</option>
              {sources.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.title}
                </option>
              ))}
            </select>
          </label>
          {chosen && (
            <>
              <p>
                {chosen.title} · {chosen.duration?.toFixed(1)} s ·{' '}
                {((chosen.size ?? 0) / 1048576).toFixed(2)} MiB
              </p>
              <audio aria-label={t('Âm thanh gốc','Original audio')}
                ref={audio}
                controls
                src={studioMedia('/api/library/assets/' + chosen.id)}
                onPlay={() => {
                  generation.current++
                  preview.stop()
                }}
              />
            </>
          )}
          <h2>{t('Cấu hình nhận diện', 'Detection settings')}</h2>
          <p>
            Spotify Basic Pitch · ONNX Runtime CPU ·{' '}
            {status?.ready
              ? t('Đã cài', 'Installed')
              : status?.installing
                ? t('Đang cài…', 'Installing…')
                : t('Chưa sẵn sàng', 'Unavailable')}
          </p>
                  {status?.setupSupported===false&&<p>{t('Trình cài AI hiện hỗ trợ Windows x64.','The AI runtime installer currently supports Windows x64.')}</p>}
          {status && !status.ready && status.setupSupported!==false && (
            <button
              disabled={status.installing}
              onClick={() =>
                run(async () => {
                  setStatus(await ai<Status>('setup', 'POST'))
                })
              }
            >
              {t('Thiết lập AI', 'Set up AI')} ·{' '}
              {(
                (status.model.wheelBytes + status.model.bytes) /
                1048576
              ).toFixed(1)}{' '}
              MiB
            </button>
          )}
          {status?.error && <p role="alert">{status.error}</p>}
          <p>
            {t(
              'Phù hợp với piano, guitar hoặc giọng hát đơn. Với bản phối, kết quả có thể chứa nốt từ nhiều nhạc cụ.',
              'Best with solo piano, guitar or voice. A full mix can produce notes from several instruments.',
            )}
          </p>
          <label>
            {t('Bộ ngưỡng', 'Threshold preset')}
            <select
              value={presets.findIndex(
                (v) => (Object.keys(defaults) as (keyof Settings)[]).every(k=>v[k]===settings[k]),
              )}
              onChange={(e) =>
                setSettings({ ...presets[Number(e.target.value)] })
              }
            >
              <option value={-1} disabled>
                {t('Tùy chỉnh', 'Custom')}
              </option>
              {[
                t('Cân bằng · Basic Pitch gốc', 'Balanced · Original Basic Pitch'),
                t('Giảm nốt nhiễu', 'Fewer extra notes'),
                t('Nhạy hơn', 'Sensitive'),
                t('Piano solo · Piano Clean','Solo piano · Piano Clean'),
              ].map((s, i) => (
                <option key={i} value={i}>
                  {s}
                </option>
              ))}
            </select>
          </label>
          <form
            onSubmit={(e) => {
              e.preventDefault()
              start(false)
            }}
          >
            <details>
              <summary>{t('Thông số nâng cao', 'Advanced settings')}</summary>
              <div className="ai-fields">
                {fields.map(([k, v, e, min, max, step]) => (
                  <label key={k}>
                    {t(v, e)}
                    <input
                      type="number"
                      min={min}
                      max={max}
                      step={step}
                      required={k !== 'low' && k !== 'high'}
                      value={settings[k] ?? ''}
                      onChange={(evt) =>
                        setSettings({
                          ...settings,
                          [k]:
                            evt.target.value === ''
                              ? null
                              : Number(evt.target.value),
                        })
                      }
                    />
                  </label>
                ))}
                <label>{t('Dung sai năng lượng (frame)','Energy tolerance (frames)')}<input type="number" min={1} max={30} step={1} required value={settings.energyTolerance} onChange={e=>setSettings({...settings,energyTolerance:e.target.valueAsNumber})}/></label>
                <label>{t('Ước lượng khi nhả phím','Release estimate')}<select value={settings.release} onChange={e=>setSettings({...settings,release:e.target.value as Settings['release']})}><option value="original">Basic Pitch</option><option value="activation">{t('Suy giảm activation','Activation decay')}</option></select></label>
                <label><input type="checkbox" checked={settings.inferOnsets} onChange={e=>setSettings({...settings,inferOnsets:e.target.checked})}/>{t('Suy thêm onset từ frame','Infer onsets from frames')}</label>
                <label><input type="checkbox" checked={settings.melodia} onChange={e=>setSettings({...settings,melodia:e.target.checked})}/>{t('Khôi phục nốt Melodia','Melodia recovery')}</label>
              </div>
            </details>
            <button
              className="ai-primary"
              disabled={busy || !chosen || !status?.ready}
            >
              {t('Phân tích âm thanh', 'Transcribe audio')}
            </button>
          </form>
        </section>
        <section className="lib-card">
          <h2>
            <Music2 size={19} /> {t('Kết quả MIDI', 'MIDI result')}
          </h2>
          {active ? (
            <>
              <h3>{active.title}</h3>
              <p role="status">
                {
                  (stages[active.state] ?? [active.state, active.state])[
                    vi ? 0 : 1
                  ]
                }{' '}
                ·{' '}
                {active.summary
                  ? active.summary.workerSeconds.toFixed(2) + ' s'
                  : !terminal(active.state)
                    ? Math.max(0, now / 1000 - active.created).toFixed(0) + ' s'
                    : ''}
              </p>
              <small>
                {active.model.id} · {active.model.pipeline} / {active.model.postprocess} · {active.settings.onset} /{' '}
                {active.settings.frame} · {active.settings.minimumMs} ms
                {' · '}{active.settings.release??'original'} · {active.settings.energyTolerance??11} frames
                {' · '}Melodia {active.settings.melodia===false?'−':'+'} · inferred onset {active.settings.inferOnsets===false?'−':'+'}
                {' · '}{active.settings.low??27.5}–{active.settings.high??4186} Hz
                {active.summary?.removedCount!==undefined&&' · '+t('Hậu xử lý loại ','Postprocessing removed ')+active.summary.removedCount}
              </small>
              {!terminal(active.state) && (
                <>
                  <progress
                    aria-label={t('Tiến độ', 'Progress')}
                    value={active.done ?? undefined}
                    max={active.total ?? undefined}
                  />
                  <button
                    onClick={() => run(() => jobAction('jobs/' + id, 'DELETE'))}
                  >
                    {t('Hủy', 'Cancel')}
                  </button>
                </>
              )}
              {active.error && <p role="alert">{problem(Error(active.error),vi)}</p>}
              {hasResult && (
                <>
                  <p>
                    <strong>
                      {result.count} {t('nốt', 'notes')}
                    </strong>{' '}
                    · {result.duration.toFixed(2)} s{' '}
                    {result.pitches.length
                      ? ' · MIDI ' + result.pitches.join('–')
                      : ''}
                  </p>
                  <svg
                    className="ai-roll"
                    viewBox="0 0 600 100"
                    preserveAspectRatio="none"
                    role="img"
                    aria-label={t(
                      'Piano roll từ nốt AI',
                      'Detected piano roll',
                    )}
                  >
                    {result.events
                      .filter(
                        (_, i) =>
                          i % Math.max(1, Math.ceil(result.count / 1800)) === 0,
                      )
                      .map(([a, b, p, v], i) => (
                        <rect
                          key={i}
                          x={(600 * a) / result.duration}
                          y={95 - (p - 21) * 1.07}
                          width={Math.max(1, (600 * (b - a)) / result.duration)}
                          height="2.5"
                          opacity={0.35 + v * 0.65}
                        />
                      ))}
                  </svg>
                  {result.warnings.map((w) => (
                    <p key={w}>{(warnings[w] ?? [w, w])[vi ? 0 : 1]}</p>
                  ))}
                </>
              )}
              {detected && (
                <>
                  <div className="lib-actions">
                    <button
                      disabled={busy || chosen?.id !== active.source}
                      onClick={() =>
                        run(async () => {
                          stop()
                          if (audio.current) {
                            audio.current.currentTime = 0
                            await audio.current.play()
                          }
                        })
                      }
                    >
                      {t('A · Nghe bản gốc', 'A · Original')}
                    </button>
                    <button
                      disabled={busy}
                      onClick={() =>
                        playing === 'playing'
                          ? stop()
                          : run(() => listen('preview'))
                      }
                    >
                      {playing === 'playing'
                        ? t('Dừng MIDI', 'Stop MIDI')
                        : t('B · Nghe MIDI AI', 'B · Preview AI MIDI')}
                    </button>
                    <a href={studioMedia('/api/ai/jobs/' + id + '/midi')} download>
                      <Download size={15} /> {t('Tải MIDI','Download MIDI')}
                    </a>
                  </div>
                  <div className="lib-actions">
                    <button
                      disabled={busy}
                      onClick={() =>
                        run(async () => {
                          await ai('jobs/' + id + '/save', 'POST')
                          setMessage(
                            t(
                              'Đã lưu MIDI vào thư viện.',
                              'MIDI saved to library.',
                            ),
                          )
                        })
                      }
                    >
                      {t('Lưu vào thư viện', 'Save to library')}
                    </button>
                    <button disabled={busy} onClick={()=>run(()=>listen('edit'))}>{t('Chỉnh sửa MIDI','Edit MIDI')}</button>
                    <select
                      aria-label={t('Chế độ Studio' , 'Studio mode')}
                      value={mode}
                      onChange={(e) => setMode(e.target.value as Play)}
                    >
                      {(
                        [
                          'auto',
                          'falling',
                          'guided',
                          'wait',
                          'game',
                          'practice',
                        ] as const
                      ).map((k, i) => (
                        <option key={k} value={k}>
                          {
                            [
                              t('Tự phát', 'Auto'),
                              t('Nốt rơi', 'Falling notes'),
                              t('Hướng dẫn', 'Guided'),
                              t('Chờ đánh', 'Wait'),
                              'Game',
                              'Practice',
                            ][i]
                          }
                        </option>
                      ))}
                    </select>
                    <button
                      disabled={busy}
                      onClick={() => run(() => listen(mode))}
                    >
                      {t('Mở trong Studio', 'Open in Studio')}
                    </button>
                    <button
                      disabled={busy}
                      onClick={() => run(() => listen('wait'))}
                    >
                      {t('Học ngay', 'Learn now')}
                    </button>
                  </div>
                </>
              )}
              {terminal(active.state) && (
                <div className="lib-actions">
                  <button
                    disabled={
                      busy || !status?.ready || chosen?.id !== active.source
                    }
                    onClick={() => start(true)}
                  >
                    {t('Chạy lại AI', 'Run AI again')}
                  </button>
                  {['failed', 'cancelled'].includes(active.state) && (
                    <button
                      disabled={busy}
                      onClick={() =>
                        run(() => jobAction('jobs/' + id + '/retry', 'POST'))
                      }
                    >
                      {t('Thử lại', 'Retry')}
                    </button>
                  )}
                  <button
                    disabled={busy}
                    onClick={() =>
                      run(async () => {
                        stop()
                        await ai('jobs/' + id + '/result', 'DELETE')
                        setId('')
                        refresh((n) => n + 1)
                      })
                    }
                  >
                    {t('Xóa kết quả AI', 'Delete AI result')}
                  </button>
                </div>
              )}
            </>
          ) : (
            <p>
              {t(
                'Chọn âm thanh rồi nhấn Phân tích âm thanh.',
                'Choose a recording and select Transcribe audio.',
              )}
            </p>
          )}
          <p role="status">{message}</p>
          {error && <p role="alert">{error}</p>}
        </section>
      </div>
      {jobs.length > 0 && (
        <section className="lib-card ai-history">
          <h2>{t('Các lần nhận diện', 'Transcription history')}</h2>
          {jobs.map((j) => (
            <button
              key={j.id}
              className="lib-row"
              aria-pressed={j.id === id}
              onClick={() => {
                stop()
                select(sources.find((s) => s.id === j.source))
                setId(j.id)
                setSettings({ ...defaults, ...j.settings })
                setMessage('')
              }}
            >
              <strong>{j.title}</strong>
              <span>
                {(stages[j.state] ?? [j.state, j.state])[vi ? 0 : 1]} ·{' '}
                {j.settings.onset} / {j.settings.frame} · {j.settings.minimumMs}{' '}
                ms{' '}
                {j.summary
                  ? ' · ' + j.summary.workerSeconds.toFixed(2)+' s · ' + j.summary.count + ' ' + t('nốt', 'notes')
                  : ''}
              </span>
            </button>
          ))}
        </section>
      )}
    </section>
  )
}
