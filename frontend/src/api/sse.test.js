import { describe, expect, it } from 'vitest'
import { createSSEParser } from './sse'

describe('createSSEParser', () => {
  it('解析单个完整事件', () => {
    const push = createSSEParser()
    const events = push('event: content\ndata: {"delta":"你好"}\n\n')
    expect(events).toEqual([{ event: 'content', data: { delta: '你好' } }])
  })

  it('处理跨块切分与多行 data', () => {
    const push = createSSEParser()
    expect(push('event: content\ndata: {"delta":"你')).toEqual([])
    const events = push('好"}\n\nevent: done\ndata: {"status":"completed"}\n\n')
    expect(events).toEqual([
      { event: 'content', data: { delta: '你好' } },
      { event: 'done', data: { status: 'completed' } },
    ])
  })

  it('忽略心跳并兼容 CRLF', () => {
    const push = createSSEParser()
    const events = push(': ping\r\n\r\nevent: thinking\r\ndata: {"delta":"思考"}\r\n\r\n')
    expect(events).toEqual([{ event: 'thinking', data: { delta: '思考' } }])
  })

  it('跳过非法 JSON 事件', () => {
    const push = createSSEParser()
    expect(push('event: content\ndata: not-json\n\n')).toEqual([])
  })
})
