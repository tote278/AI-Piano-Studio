/** Format a timestamp in the viewer's local timezone with a fixed Vietnamese layout. */
export function formatVietnameseDateTime(date: Date): string {
  if (!Number.isFinite(date.getTime())) return '—'
  const pad = (value: number) => String(value).padStart(2, '0')
  const calendar = [pad(date.getDate()), pad(date.getMonth() + 1), String(date.getFullYear()).padStart(4, '0')].join('/')
  const clock = [date.getHours(), date.getMinutes(), date.getSeconds()].map(pad).join(':')
  return calendar + ', ' + clock
}
