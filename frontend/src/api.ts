import {studioFetch} from './studioFetch'
export function isHealthy(value: unknown): boolean {
  return (
    typeof value === 'object' &&
    value !== null &&
    'status' in value &&
    value.status === 'ok'
  )
}

export async function readHealth(signal: AbortSignal): Promise<boolean> {
  const response = await studioFetch('/api/health', { signal, cache: 'no-store' })
  return response.ok && isHealthy(await response.json())
}
