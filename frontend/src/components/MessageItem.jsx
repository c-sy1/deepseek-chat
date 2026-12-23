import Markdown from './Markdown'
import SearchPanel from './SearchPanel'
import ThinkingPanel from './ThinkingPanel'
import { formatTime } from '../utils/format'

export default function MessageItem({ message, streaming = false }) {
  if (message.role === 'user') {
    return (
      <div className="msg-row user">
        <div className="msg-user-bubble">{message.content}</div>
        {message.created_at ? <div className="msg-meta">{formatTime(message.created_at)}</div> : null}
      </div>
    )
  }

  const reasoning = message.reasoning_content || ''
  const sources = message.annotations?.sources || message.sources || []
  const events = message.searchEvents || []
  const status = message.status || (streaming ? 'streaming' : 'completed')

  return (
    <div className="msg-row">
      <div className="assistant-head">
        <span className="assistant-avatar" aria-hidden="true">
          DS
        </span>
        <span>DeepSeek</span>
        {message.model ? <span className="status-tag">{message.model}</span> : null}
      </div>

      <div className="assistant-body">
        {reasoning ? (
          <ThinkingPanel
            reasoning={reasoning}
            streaming={status === 'streaming'}
            durationMs={message.duration_ms || 0}
          />
        ) : null}

        {events.length || sources.length ? (
          <SearchPanel events={events} sources={sources} streaming={status === 'streaming'} />
        ) : null}

        {message.content ? <Markdown content={message.content} streaming={status === 'streaming'} /> : null}

        {!message.content && status === 'streaming' && !reasoning ? (
          <div className="md">
            <span className="dot-pulse" aria-hidden="true" /> 正在生成…
          </div>
        ) : null}

        {message.error ? <p className="status-tag error">{message.error}</p> : null}

        <div className="msg-meta">
          {status === 'streaming' ? <span className="status-tag">生成中…</span> : null}
          {status === 'stopped' ? <span className="status-tag">已停止</span> : null}
          {status === 'error' ? <span className="status-tag error">生成失败</span> : null}
          {message.usage?.total_tokens ? <span>{message.usage.total_tokens} tokens</span> : null}
          {message.created_at ? <span>{formatTime(message.created_at)}</span> : null}
        </div>
      </div>
    </div>
  )
}
