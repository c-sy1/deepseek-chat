import { useEffect, useState } from 'react'
import { formatDuration } from '../utils/format'

export default function ThinkingPanel({ reasoning, streaming, durationMs = 0 }) {
  const [open, setOpen] = useState(streaming)

  useEffect(() => {
    setOpen(streaming)
  }, [streaming])

  if (!reasoning) return null

  const label = streaming ? '正在深度思考…' : `已深度思考（${formatDuration(durationMs)}）`

  return (
    <div className="thinking-panel">
      <button className="thinking-head" type="button" onClick={() => setOpen((prev) => !prev)} aria-expanded={open}>
        {streaming ? <span className="dot-pulse" aria-hidden="true" /> : <span aria-hidden="true">◈</span>}
        <span>{label}</span>
        <span className="chevron">{open ? '▴' : '▾'}</span>
      </button>
      {open ? <div className="panel-body">{reasoning}</div> : null}
    </div>
  )
}
