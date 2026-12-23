import { useEffect, useRef, useState } from 'react'

const MODE_LABEL = {
  native: '原生联网',
  rag_fallback: '检索增强',
}

export default function ModelSelector({ models, value, onChange, disabled }) {
  const [open, setOpen] = useState(false)
  const ref = useRef(null)
  const current = models.find((item) => item.id === value) || models[0]

  useEffect(() => {
    if (!open) return undefined
    function handleClick(event) {
      if (ref.current && !ref.current.contains(event.target)) setOpen(false)
    }
    document.addEventListener('mousedown', handleClick)
    return () => document.removeEventListener('mousedown', handleClick)
  }, [open])

  if (!models.length) return null

  return (
    <div className="model-select" ref={ref}>
      <button
        type="button"
        className="model-trigger"
        onClick={() => setOpen((prev) => !prev)}
        disabled={disabled}
        aria-haspopup="listbox"
        aria-expanded={open}
      >
        {current?.name || value}
        <span className="chevron">▾</span>
      </button>

      {open ? (
        <div className="model-menu" role="listbox">
          {models.map((item) => (
            <button
              key={item.id}
              type="button"
              role="option"
              aria-selected={item.id === value}
              className={`model-option${item.id === value ? ' selected' : ''}`}
              onClick={() => {
                onChange(item.id)
                setOpen(false)
              }}
            >
              <span className="model-name">
                {item.name}
                {item.capabilities?.web_search ? (
                  <span className="cap-tag">{MODE_LABEL[item.capabilities.web_search_mode] || '联网'}</span>
                ) : null}
              </span>
              <span className="model-desc">{item.description}</span>
            </button>
          ))}
        </div>
      ) : null}
    </div>
  )
}
