import { useEffect, useState } from 'react'
import { safeUrl, sourceHost } from '../utils/format'

const ACTION_LABEL = {
  call_started: '正在检索',
  call_completed: '检索完成',
  step_reasoning_done: '推理步骤完成',
}

function normalizeSources(sources = []) {
  return sources.filter((item) => item && safeUrl(item.url))
}

export default function SearchPanel({ events = [], sources = [], streaming = false }) {
  const [open, setOpen] = useState(streaming)
  const list = normalizeSources(sources)

  useEffect(() => {
    setOpen(streaming)
  }, [streaming])

  if (!events.length && !list.length) return null

  const finished = events.some((item) => item.type === 'search_completed')
  const failed = events.some((item) => item.type === 'search_failed')
  const searching = streaming && !finished && !failed

  let label
  if (failed) label = '联网检索不可用，已改用模型知识回答'
  else if (searching) label = '正在联网搜索…'
  else if (list.length) label = `已搜索 ${list.length} 个来源`
  else label = '已完成联网检索'

  const actions = events
    .filter((item) => item.type === 'call_started' || item.type === 'call_completed')
    .slice(-4)

  return (
    <div className="search-panel">
      <button className="search-head" type="button" onClick={() => setOpen((prev) => !prev)} aria-expanded={open}>
        {searching ? <span className="dot-pulse" aria-hidden="true" /> : <span aria-hidden="true">◎</span>}
        <span className="search-status">{label}</span>
        <span className="chevron">{open ? '▴' : '▾'}</span>
      </button>

      {open ? (
        <>
          {actions.map((item, index) => (
            <div className="search-action" key={`${item.type}-${index}`}>
              {ACTION_LABEL[item.type] || item.type}
              {item.call?.action ? `：${item.call.action}` : ''}
              {item.call?.kind ? `（${item.call.kind}）` : ''}
            </div>
          ))}
          {list.length ? (
            <div className="source-list">
              {list.map((source, index) => {
                const url = safeUrl(source.url)
                return (
                  <a
                    className="source-card"
                    key={`${url}-${index}`}
                    href={url}
                    target="_blank"
                    rel="noopener noreferrer"
                  >
                    <span className="source-title">
                      [{index + 1}] {source.title || url}
                    </span>
                    <span className="source-meta">
                      {[source.site_name || sourceHost(url), source.published_at].filter(Boolean).join(' · ')}
                    </span>
                  </a>
                )
              })}
            </div>
          ) : null}
        </>
      ) : null}
    </div>
  )
}
