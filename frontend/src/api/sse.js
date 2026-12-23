import { ApiError, getToken, notifyUnauthorized } from './client'

/**
 * 增量 SSE 解析器：兼容 \r\n、跨块切分、多行 data 与心跳注释。
 * 返回 push(chunk) => [{ event, data }]
 */
export function createSSEParser() {
  let buffer = ''

  return function push(chunk) {
    buffer = (buffer + chunk).replace(/\r\n/g, '\n')
    const events = []
    let index = buffer.indexOf('\n\n')
    while (index >= 0) {
      const block = buffer.slice(0, index)
      buffer = buffer.slice(index + 2)
      const parsed = parseBlock(block)
      if (parsed) events.push(parsed)
      index = buffer.indexOf('\n\n')
    }
    return events
  }
}

function parseBlock(block) {
  let eventName = 'message'
  const dataLines = []
  for (const line of block.split('\n')) {
    if (!line || line.startsWith(':')) continue
    if (line.startsWith('event:')) eventName = line.slice(6).trim()
    else if (line.startsWith('data:')) dataLines.push(line.slice(5).trim())
  }
  if (!dataLines.length) return null
  try {
    return { event: eventName, data: JSON.parse(dataLines.join('\n')) }
  } catch {
    return null
  }
}

/** 以 POST + ReadableStream 方式消费 SSE（EventSource 不支持 POST 与鉴权头）。 */
export async function streamChat(payload, { signal, onEvent } = {}) {
  const token = getToken()
  const response = await fetch('/api/chat/stream', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    body: JSON.stringify(payload),
    signal,
  })

  if (response.status === 401) notifyUnauthorized()
  if (!response.ok || !response.body) {
    const text = await response.text().catch(() => '')
    let message = `请求失败（${response.status}）`
    try {
      const data = JSON.parse(text)
      if (data && typeof data.detail === 'string') message = data.detail
    } catch {
      /* 忽略非 JSON 响应体 */
    }
    throw new ApiError(message, response.status)
  }

  const reader = response.body.getReader()
  const decoder = new TextDecoder('utf-8')
  const push = createSSEParser()

  while (true) {
    const { value, done } = await reader.read()
    if (done) break
    for (const item of push(decoder.decode(value, { stream: true }))) {
      onEvent?.(item.event, item.data)
    }
  }
  for (const item of push(decoder.decode())) {
    onEvent?.(item.event, item.data)
  }
}
