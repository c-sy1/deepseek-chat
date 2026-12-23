import { useEffect, useRef } from 'react'

export default function Composer({
  value,
  onChange,
  onSend,
  onStop,
  streaming,
  thinking,
  webSearch,
  onToggleThinking,
  onToggleWebSearch,
  modelHint,
}) {
  const textareaRef = useRef(null)
  const composingRef = useRef(false)

  useEffect(() => {
    const element = textareaRef.current
    if (!element) return
    element.style.height = 'auto'
    element.style.height = `${Math.min(element.scrollHeight, 200)}px`
  }, [value])

  function submit() {
    const text = value.trim()
    if (!text || streaming) return
    onSend(text)
  }

  function handleKeyDown(event) {
    if (event.key !== 'Enter' || event.shiftKey) return
    if (composingRef.current || event.nativeEvent.isComposing) return
    event.preventDefault()
    submit()
  }

  return (
    <div className="composer-wrap">
      <div className="composer">
        <textarea
          ref={textareaRef}
          value={value}
          placeholder={modelHint ? `给 ${modelHint} 发送消息…` : '给 DeepSeek 发送消息…'}
          rows={1}
          onChange={(event) => onChange(event.target.value)}
          onKeyDown={handleKeyDown}
          onCompositionStart={() => {
            composingRef.current = true
          }}
          onCompositionEnd={() => {
            composingRef.current = false
          }}
          aria-label="消息输入框"
        />

        <div className="composer-actions">
          <button
            type="button"
            className={`pill${thinking ? ' active' : ''}`}
            onClick={onToggleThinking}
            aria-pressed={thinking}
          >
            <span className="pill-dot" aria-hidden="true" />
            深度思考
          </button>
          <button
            type="button"
            className={`pill${webSearch ? ' active' : ''}`}
            onClick={onToggleWebSearch}
            aria-pressed={webSearch}
          >
            <span className="pill-dot" aria-hidden="true" />
            联网搜索
          </button>

          {streaming ? (
            <button type="button" className="send-btn stop" onClick={onStop} aria-label="停止生成">
              ■
            </button>
          ) : (
            <button
              type="button"
              className="send-btn"
              onClick={submit}
              disabled={!value.trim()}
              aria-label="发送消息"
            >
              ↑
            </button>
          )}
        </div>
      </div>
      <p className="composer-hint">Enter 发送 · Shift + Enter 换行 · 内容由 AI 生成，请核实关键信息</p>
    </div>
  )
}
