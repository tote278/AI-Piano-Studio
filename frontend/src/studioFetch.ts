type Scope = {csrf: string; session: string}
let current: Scope | undefined
let invalidated = false
let pending = new AbortController()

export function configureStudio(scope?: Scope) {
  current = scope
  invalidated = false
  pending = new AbortController()
}

export function invalidateStudio() {
  invalidated = true
  pending.abort()
}

export function studioMedia(url: string) {
  return current ? url + '?scope=' + encodeURIComponent(current.session) : url
}

export async function studioFetch(url: string, init: RequestInit = {}) {
  if (invalidated) throw new DOMException('Session changed', 'AbortError')
  if (!current || !url.startsWith('/api/')) return fetch(url, init)
  const headers = new Headers(init.headers)
  headers.set('X-Studio-CSRF', current.csrf)
  if (init.method && !['GET', 'HEAD'].includes(init.method.toUpperCase())) headers.set('X-Studio-Library', '1')
  const signal = init.signal ? AbortSignal.any([pending.signal, init.signal]) : pending.signal
  const response = await fetch(url, {...init, headers, signal, cache: 'no-store'})
  if (response.status === 401 || response.status === 403) {
    const detail = await response.clone().json().catch(() => ({}))
    if (response.status === 401 || detail.detail === 'csrf_or_session_changed') {
      window.dispatchEvent(new Event('studio-session-check'))
    }
  }
  return response
}
