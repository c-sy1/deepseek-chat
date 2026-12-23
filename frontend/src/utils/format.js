export function formatTime(value) {
  if (!value) return ''
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return ''
  const now = new Date()
  const sameDay = date.toDateString() === now.toDateString()
  const time = date.toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' })
  if (sameDay) return time
  return `${date.getMonth() + 1}/${date.getDate()} ${time}`
}

export function formatDuration(ms) {
  if (!ms || ms < 0) return '0 秒'
  const seconds = ms / 1000
  if (seconds < 60) return `${seconds.toFixed(0)} 秒`
  return `${Math.floor(seconds / 60)} 分 ${Math.round(seconds % 60)} 秒`
}

export function truncate(text, max = 22) {
  if (!text) return ''
  const cleaned = String(text).replace(/\s+/g, ' ').trim()
  return cleaned.length > max ? `${cleaned.slice(0, max)}…` : cleaned
}

export function safeUrl(value) {
  if (!value) return ''
  try {
    const url = new URL(value, window.location.origin)
    return ['http:', 'https:'].includes(url.protocol) ? url.toString() : ''
  } catch {
    return ''
  }
}

export function sourceHost(value) {
  const url = safeUrl(value)
  if (!url) return ''
  try {
    return new URL(url).hostname.replace(/^www\./, '')
  } catch {
    return ''
  }
}

export function mergeSources(current = [], incoming = []) {
  const seen = new Set(current.map((item) => item.url))
  const merged = [...current]
  for (const item of incoming) {
    if (!item || !item.url || seen.has(item.url)) continue
    seen.add(item.url)
    merged.push(item)
  }
  return merged
}

export function groupConversations(list = []) {
  const today = []
  const earlier = []
  const now = new Date()
  for (const item of list) {
    const date = new Date(item.updated_at)
    const isToday = !Number.isNaN(date.getTime()) && date.toDateString() === now.toDateString()
    ;(isToday ? today : earlier).push(item)
  }
  return [
    { label: '今天', items: today },
    { label: '更早', items: earlier },
  ].filter((group) => group.items.length > 0)
}
