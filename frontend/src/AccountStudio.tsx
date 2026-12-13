import {useEffect, useRef, useState, type FormEvent} from 'react'
import App from './App'
import {formatVietnameseDateTime} from './dateTime'
import {configureStudio, invalidateStudio, studioFetch} from './studioFetch'
import './account.css'

type User = {created: number; last_login?:number; id: string; username: string; name: string; role: 'user' | 'admin'; session_id: string; preferences: unknown}
type Status = {profile: string; version?: string; user?: User; csrf?: string; registration?: boolean}
type AdminUser = {id: string; username: string; name: string; role: string; locked: number; quota: number}
type Job = {id: string; owner: string; state: string}
type Audit = {action: string; actor: string | null; target: string; created: number}
type Totals = {version: string; users: number; active: number; running: number; queued: number; storageBytes: number;
  backendBytes: number | null; workers: (number | null)[]; sqlite: string; profile?: string;
  backendCpuSeconds?: number; uptimeSeconds?: number; lastBackupAt?: number | null}
const channelName = 'studio-account'
const isAuth = (profile: string) => profile === 'server-auth' || profile === 'server-auth-https' || profile === 'server-auth-private' || profile === 'server-auth-tunnel'
const mib = (n: number | null) => n === null ? '—' : (n / 1048576).toFixed(1) + ' MiB'
const displayDate = (date: Date, vi: boolean) => vi ? formatVietnameseDateTime(date) : date.toLocaleString()
const date = (seconds: number, vi: boolean) => displayDate(new Date(seconds * 1000), vi)

async function account<T>(path: string, method = 'GET', payload?: unknown): Promise<T> {
  const response = await studioFetch('/api/' + path, {
    method, headers: {'X-Studio-Library': '1', 'Content-Type': 'application/json'},
    body: payload === undefined ? undefined : JSON.stringify(payload),
  })
  if (!response.ok) {
    const issue = await response.json().catch(() => ({}))
    throw new Error(issue.detail ?? 'unavailable')
  }
  return (response.status === 204 ? undefined : await response.json()) as T
}

function message(error: unknown, vi: boolean) {
  const code = error instanceof Error ? error.message : ''
  const messages: Record<string, [string, string]> = {
    invalid_credentials: ['Tên đăng nhập hoặc mật khẩu không hợp lệ.', 'Invalid username or password.'],
    invalid_account: ['Kiểm tra tên và mật khẩu từ 12 đến 128 ký tự.', 'Review the name and use 12 to 128 password characters.'],
    invalid_request: ['Kiểm tra lại thông tin đã nhập.', 'Review the information you entered.'],
    account_unavailable: ['Tên đăng nhập đã được dùng.', 'The username is unavailable.'],
    account_capacity: ['Studio đã đủ tài khoản. Liên hệ người vận hành.', 'Studio has reached its account limit. Contact the operator.'],
    registration_closed: ['Đăng ký hiện đã đóng.', 'Registration is closed.'],
    rate_limited: ['Vui lòng chờ rồi thử lại.', 'Wait a moment before trying again.'],
    backup_busy: ['Hãy chờ tác vụ AI kết thúc trước khi xuất.', 'Wait for active AI jobs before exporting.'],
    admin_self_lock: ['Bạn đang dùng tài khoản này.', 'You are using this account.'],
  }
  return (messages[code] ?? ['Thao tác chưa thực hiện được.', 'The operation could not be completed.'])[vi ? 0 : 1]
}

export default function AccountStudio() {
  const [status, setStatus] = useState<Status>()
  const [failed, setFailed] = useState(false)
  const [registered,setRegistered] = useState(false)
  const [panel, setPanel] = useState<'login' | 'register' | 'profile' | 'admin'>()
  const [changing, setChanging] = useState(false)
  const [language, setLanguage] = useState(document.documentElement.lang)
  const channel = useRef<BroadcastChannel | undefined>(undefined)
  const reloading = useRef(false)
  const vi = language !== 'en'
  const t = (a: string, b: string) => vi ? a : b

  function reload(broadcast = false) {
    if (reloading.current) return
    reloading.current = true
    invalidateStudio()
    setChanging(true)
    if (broadcast) channel.current?.postMessage('session-changed')
    window.location.reload()
  }

  useEffect(() => {
    const controller = new AbortController()
    let previous: string | undefined
    let loaded = false
    async function refresh() {
      try {
        const response = await fetch('/api/account/status', {cache: 'no-store', signal: controller.signal})
        if (!response.ok) throw new Error('status')
        const result: Status = await response.json()
        if (controller.signal.aborted) return
        const next = result.user?.session_id
        if (loaded) {
          if (previous !== next) reload()
          return
        }
        loaded = true
        previous = next
        const local = isAuth(result.profile)
        configureStudio(local && next && result.csrf ? {session: next, csrf: result.csrf} : undefined)
        setStatus(result)
        if (local && 'BroadcastChannel' in window) {
          channel.current = new BroadcastChannel(channelName)
          channel.current.onmessage = () => void refresh()
        }
      } catch {
        if (!controller.signal.aborted && !loaded) setFailed(true)
      }
    }
    const onFocus = () => { if (!document.hidden) void refresh() }
    const check = () => void refresh()
    // Changes in the same browser share a cookie. A reload clears the previous identity and all its requests.
    const monitor = new MutationObserver(() => setLanguage(document.documentElement.lang))
    monitor.observe(document.documentElement, {attributes: true, attributeFilter: ['lang']})
    void refresh()
    const timer = window.setInterval(() => {if (loaded && channel.current) onFocus()}, 4000)
    document.addEventListener('visibilitychange', onFocus)
    window.addEventListener('focus', onFocus)
    window.addEventListener('pageshow', onFocus)
    window.addEventListener('studio-session-check', check)
    return () => {
      controller.abort()
      channel.current?.close()
      channel.current = undefined
      monitor.disconnect()
      window.clearInterval(timer)
      document.removeEventListener('visibilitychange', onFocus)
      window.removeEventListener('focus', onFocus)
      window.removeEventListener('pageshow', onFocus)
      window.removeEventListener('studio-session-check', check)
    }
  }, [])

  if (changing) return <main className="account-loading" role="status">{t('Đang đổi phiên…', 'Switching sessions…')}</main>
  if (failed) return <main className="account-loading">
    <p role="alert">{t('Không đọc được phiên Studio.', 'Studio session unavailable.')}</p>
    <button className="outline-button" onClick={() => reload()}>{t('Thử lại', 'Retry')}</button>
  </main>
  if (!status) return <main className="account-loading" role="status">{t('Đang mở Studio…', 'Opening Studio…')}</main>
  if (!isAuth(status.profile)) return <App/>
  const canAdmin = status.profile !== 'server-auth-tunnel' && status.user?.role === 'admin'
  const user = status.user
  return <>
    <div className="account-bar">
      <span>{user ? <><b className="account-avatar" aria-hidden>{Array.from(user.name)[0]}</b>{user.name}</> :
        t('Chế độ khách', 'Guest mode')}</span>
      <div>
        {!user && <button className="outline-button" onClick={() => setPanel('login')}>{t('Đăng nhập', 'Sign in')}</button>}
        {!user && status.registration && <button className="outline-button" onClick={() => setPanel('register')}>{t('Đăng ký', 'Register')}</button>}
        {user && <button className="outline-button" onClick={() => setPanel('profile')}>{t('Tài khoản', 'Account')}</button>}
        {canAdmin && <button className="outline-button" onClick={() => setPanel('admin')}>{t('Quản trị', 'Admin')}</button>}
        {user && <button className="outline-button" onClick={() => {
          void account('account/logout','POST').then(() => reload(true)).catch(() => window.dispatchEvent(new Event('studio-session-check')))
        }}>{t('Đăng xuất', 'Sign out')}</button>}
      </div>
    </div>
    <App offlineLibrary={status.profile === 'server-auth-tunnel'} guest={!user} authenticated={Boolean(user)} accountPreferences={user?.preferences}/>
    {panel && <AccountDialog heading={{
      login:t('Đăng nhập','Sign in'), register:t('Đăng ký','Register'),
      profile:t('Tài khoản','Account'), admin:t('Quản trị','Admin'),
    }[panel]} close={() => setPanel(undefined)} vi={vi}>
      {panel==='login'&&registered&&<p role="status">{t('Đã tạo tài khoản. Đăng nhập, rồi chọn Thư viện → Khám phá để nghe và lưu bài đầu tiên.','Account created. Sign in, then open Library → Discover to play and save your first piece.')}</p>}
      {(panel === 'login' || panel === 'register') && <SignIn key={panel} vi={vi} register={panel === 'register'}
        finish={() => {if(panel==='register'){setRegistered(true);setPanel('login')}else reload(true)}}/>}
      {panel === 'profile' && user && <Profile user={user} vi={vi} recheck={() => reload(true)}/>}
      {panel === 'admin' && canAdmin && <Admin vi={vi}/>}
    </AccountDialog>}
  </>
}

function AccountDialog({heading, close, vi, children}: {heading: string; close: () => void; vi: boolean; children: React.ReactNode}) {
  const box = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    const dialog = box.current
    dialog?.showModal()
    return () => dialog?.close()
  }, [])
  return <dialog ref={box} className="account-dialog" aria-label={heading} onCancel={event => {event.preventDefault(); close()}}>
    <header><h2>{heading}</h2><button type="button" className="outline-button" onClick={close}>{vi ? 'Đóng' : 'Close'}</button></header>
    <div className="account-content">{children}</div>
  </dialog>
}

function SignIn({vi, register, finish}: {vi: boolean; register: boolean; finish: () => void}) {
  const [problem, setProblem] = useState('')
  const [busy, setBusy] = useState(false)
  const [visible, setVisible] = useState(false)
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = event.currentTarget
    const data = new FormData(form)
    if (register && data.get('password') !== data.get('confirmation')) {
      setProblem(vi ? 'Hai mật khẩu chưa khớp.' : 'Passwords do not match.')
      return
    }
    data.delete('confirmation')
    const payload = register ? Object.fromEntries(data) : {...Object.fromEntries(data), remember:data.has('remember')}
    setBusy(true)
    setProblem('')
    try {
      await account(register ? 'account/register' : 'account/login', 'POST', payload)
      form.reset()
      finish()
    } catch (error) {setProblem(message(error,vi))}
    finally {setBusy(false)}
  }
  return <form onSubmit={submit}>
    {register && <label>{vi ? 'Tên hiển thị' : 'Display name'}<input required name="name" autoComplete="name" maxLength={80}/></label>}
    <label>{vi ? 'Tên đăng nhập' : 'Username'}<input required autoCapitalize="none" spellCheck={false} name="username" autoComplete="username" maxLength={32}/></label>
    <label>{vi ? 'Mật khẩu' : 'Password'}<input required name="password" type={visible ? "text" : "password"}
      autoComplete={register ? 'new-password' : 'current-password'} minLength={register ? 12 : 1} maxLength={128}/></label>
    {register && <label>{vi?'Xác nhận mật khẩu':'Confirm password'}<input name="confirmation" type={visible?'text':'password'} autoComplete="new-password" required maxLength={128}/></label>}
    <label><input type="checkbox" checked={visible} onChange={e=>setVisible(e.target.checked)}/>{vi?'Hiện mật khẩu':'Show password'}</label>
    {!register && <label><input type="checkbox" name="remember"/>{vi?'Ghi nhớ trong 7 ngày':'Remember for 7 days'}</label>}
    {problem && <p role="alert">{problem}</p>}
    <button className="outline-button" disabled={busy}>{register ? (vi ? 'Tạo tài khoản' : 'Create account') :
      (vi ? 'Vào Studio' : 'Open Studio')}</button>
  </form>
}

function Profile({user,vi,recheck}: {user: User; vi: boolean; recheck: () => void}) {
  const t = (a: string,b: string) => vi ? a : b
  const [sessions, setSessions] = useState<{id: string; created: number; expires: number}[]>([])
  const [stats, setStats] = useState<{songs:number;arrangements:number;recentPractice:string[];practiceSessions: number; storageBytes: number; quota: number}>()
  const [problem, setProblem] = useState('')
  useEffect(() => {
    let live = true
    void Promise.all([account<typeof sessions>('account/sessions'),account<NonNullable<typeof stats>>('account/stats')])
      .then(([entries, totals]) => {if (live) {setSessions(entries); setStats(totals)}})
      .catch(error => {if (live) setProblem(message(error,vi))})
    return () => {live = false}
  },[vi])

  async function change(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    try {await account('account/password','POST',Object.fromEntries(new FormData(event.currentTarget)));recheck()}
    catch (error) {setProblem(message(error,vi))}
  }
  async function download() {
    try {
      const response = await studioFetch('/api/account/export',{method:'POST'})
      if (!response.ok) throw Error((await response.json()).detail)
      const url = URL.createObjectURL(await response.blob())
      const link = document.createElement('a')
      link.href = url
      link.download = 'AI-Piano-Studio-my-data.zip'
      link.click()
      window.setTimeout(() => URL.revokeObjectURL(url), 1000)
    } catch (error) {setProblem(message(error,vi))}
  }
  return <>
    <p><strong>{user.name}</strong> @{user.username}</p>
    <p>{t('Tham gia','Joined')} · {date(user.created, vi)}</p>
    {stats && <><p>{stats.songs} {t('bài đã lưu','saved pieces')} · {stats.arrangements} {t('bản phối','arrangements')}</p>
      {stats.recentPractice.length > 0 && <details><summary>{t('Lịch sử luyện gần đây','Recent practice')}</summary><ul>{stats.recentPractice.map((at,i)=><li key={i}>{displayDate(new Date(at), vi)}</li>)}</ul></details>}</>}
    {stats && <div className="account-usage"><p>{stats.practiceSessions} {t('lượt luyện','practice sessions')}</p><label>{t('Dung lượng đã dùng','Storage used')} · {mib(stats.storageBytes)} / {mib(stats.quota)}
      <progress value={stats.storageBytes} max={stats.quota}/></label></div>}
    <button className="outline-button" onClick={() => void download()}>{t('Xuất dữ liệu của tôi','Export my data')}</button>
    <h3>{t('Phiên đăng nhập','Sign-in sessions')}</h3>
    <ul>{sessions.map(s => <li key={s.id}>
      <span>{s.id === user.session_id ? t('Phiên hiện tại','Current session') : date(s.created, vi)} · {t('Hết hạn','Expires')} {date(s.expires, vi)}</span>
      <button className="outline-button" onClick={() => {
        void account('account/sessions/'+s.id,'DELETE').then(() => {
          if (s.id === user.session_id) recheck()
          else setSessions(items => items.filter(entry => entry.id !== s.id))
        }).catch(error => setProblem(message(error,vi)))
      }}>{t('Thu hồi','Revoke')}</button>
    </li>)}</ul>
    <h3>{t('Đổi mật khẩu','Change password')}</h3>
    <form onSubmit={change}>
      <label>{t('Mật khẩu hiện tại','Current password')}<input type="password" name="current" autoComplete="current-password" required/></label>
      <label>{t('Mật khẩu mới','New password')}<input type="password" name="replacement" autoComplete="new-password" required minLength={12} maxLength={128}/></label>
      <button className="outline-button">{t('Đổi mật khẩu','Change password')}</button>
    </form>
    {problem && <p role="alert">{problem}</p>}
  </>
}

function Admin({vi}: {vi: boolean}) {
  const t = (a:string,b:string) => vi?a:b
  const [users,setUsers] = useState<AdminUser[]>([])
  const [jobs,setJobs] = useState<Job[]>([])
  const [audit,setAudit] = useState<Audit[]>([])
  const [totals,setTotals] = useState<Totals>()
  const [problem,setProblem] = useState('')
  async function refresh() {
    const [people, queue, events, summary] = await Promise.all([
      account<AdminUser[]>('admin/users'), account<Job[]>('admin/jobs'), account<Audit[]>('admin/audit'), account<Totals>('admin/summary'),
    ])
    setUsers(people); setJobs(queue); setAudit(events); setTotals(summary)
  }
  useEffect(() => {
    const controller = new AbortController()
    const run = () => { if (!controller.signal.aborted) void refresh().catch(error => setProblem(message(error,vi))) }
    run()
    const timer = setInterval(run, 5000)
    return () => {controller.abort();clearInterval(timer)}
  },[vi])
  async function act(path:string, method:string, data?:unknown) {
    try {await account('admin/'+path,method,data);setProblem('');await refresh()}
    catch (error) {setProblem(message(error,vi))}
  }
  async function create(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = event.currentTarget
    await act('users','POST',Object.fromEntries(new FormData(form)))
    form.reset()
  }
  return <>
    {totals && <dl className="account-totals">
      {[
        [t('Phiên bản','Version'),totals.version], ['SQLite',totals.sqlite],
        [t('Hồ sơ triển khai','Deployment profile'),totals.profile??'—'],
        [t('Thời gian chạy','Uptime'),totals.uptimeSeconds===undefined?'—':totals.uptimeSeconds+' s'],
        [t('CPU backend','Backend CPU'),totals.backendCpuSeconds===undefined?'—':totals.backendCpuSeconds.toFixed(2)+' s'],
        [t('Backup gần nhất','Last backup'),totals.lastBackupAt?date(totals.lastBackupAt, vi):'—'],
        [t('Tài khoản / có phiên','Accounts / signed in'),totals.users+' / '+totals.active],
        [t('AI đang chạy / chờ','AI running / queued'),totals.running+' / '+totals.queued],
        [t('Dung lượng','Storage'),mib(totals.storageBytes)], ['RAM backend',mib(totals.backendBytes)],
        ['RAM worker',totals.workers.map(mib).join(', ')||'—'],
      ].map(([key,value]) => <div key={key}><dt>{key}</dt><dd>{value}</dd></div>)}
    </dl>}
    {problem && <p role="alert">{problem}</p>}
    <h3>{t('Tài khoản','Accounts')}</h3>
    <ul>{users.map(user => <li key={user.id}>
      <span>{user.name} @{user.username} · {user.role}</span>
      <div className="account-actions">
        <button className="outline-button" onClick={() => void act('users/'+user.id,'PATCH',{locked:!user.locked})}>
          {user.locked ? t('Mở khóa','Unlock') : t('Khóa','Lock')}
        </button>
        <button className="outline-button" onClick={() => void act('users/'+user.id,'PATCH',{revoke:true})}>{t('Thu hồi phiên','Revoke sessions')}</button>
        <form className="quota-control" onSubmit={event => {
          event.preventDefault()
          const value = Number(new FormData(event.currentTarget).get('quota'))
          void act('users/'+user.id,'PATCH',{quota:Math.round(value*1048576)})
        }}>
          <input type="number" name="quota" aria-label={t('Quota MiB','Quota MiB')} defaultValue={user.quota/1048576} min="0.0625" step="any" max={4096} required/>
          <button className="outline-button">{t('Lưu quota','Save quota')}</button>
        </form>
      </div>
    </li>)}</ul>
    <form onSubmit={create}>
      <label>{t('Tên đăng nhập','Username')}<input name="username" required maxLength={32} autoComplete="off"/></label>
      <label>{t('Tên hiển thị','Display name')}<input name="name" required maxLength={80}/></label>
      <label>{t('Mật khẩu ban đầu','Initial password')}<input name="password" required type="password" autoComplete="new-password" minLength={12} maxLength={128}/></label>
      <button className="outline-button">{t('Tạo tài khoản','Create account')}</button>
    </form>
    <h3>{t('Hàng đợi AI','AI queue')}</h3>
    {jobs.length ? <ul>{jobs.map(job => <li key={job.id}>
      <span>{job.id.slice(0,8)} · {job.state} · {users.find(user=>user.id===job.owner)?.username??'—'}</span>
      <button className="outline-button" onClick={() => void act('jobs/'+job.owner+'/'+job.id,'DELETE')}>{t('Hủy','Cancel')}</button>
    </li>)}</ul> : <p>{t('Hàng đợi trống.','Queue empty.')}</p>}
    <h3>{t('Nhật ký quản trị','Audit events')}</h3>
    <ul>{audit.slice(0,25).map((row,index) => <li key={index}>{date(row.created, vi)} · {row.action} · {
      users.find(user=>user.id===row.target)?.username??'—'
    }</li>)}</ul>
  </>
}
