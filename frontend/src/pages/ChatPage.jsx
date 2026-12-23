import { useCallback, useEffect, useRef, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { request } from '../api/client'
import { streamChat } from '../api/sse'
import Composer from '../components/Composer'
import ConfirmDialog from '../components/ConfirmDialog'
import EmptyState from '../components/EmptyState'
import MessageList from '../components/MessageList'
import ModelSelector from '../components/ModelSelector'
import Sidebar from '../components/Sidebar'
import { useAuth } from '../context/AuthContext'
import { mergeSources } from '../utils/format'

const MODEL_KEY = 'ds_model'
const THINKING_KEY = 'ds_thinking'
const SEARCH_KEY = 'ds_search'

export default function ChatPage() {
  const { conversationId } = useParams()
  const activeId = conversationId ? Number(conversationId) : null
  const navigate = useNavigate()
  const { user, logout } = useAuth()

  const [conversations, setConversations] = useState([])
  const [messages, setMessages] = useState([])
  const [models, setModels] = useState([])
  const [model, setModel] = useState(() => localStorage.getItem(MODEL_KEY) || 'deepseek-flash')
  const [thinking, setThinking] = useState(() => localStorage.getItem(THINKING_KEY) !== 'false')
  const [webSearch, setWebSearch] = useState(() => localStorage.getItem(SEARCH_KEY) === 'true')
  const [draft, setDraft] = useState('')
  const [streaming, setStreaming] = useState(null)
  const [sending, setSending] = useState(false)
  const [loadingMessages, setLoadingMessages] = useState(false)
  const [error, setError] = useState('')
  const [sidebarOpen, setSidebarOpen] = useState(false)
  const [deleteTarget, setDeleteTarget] = useState(null)

  const streamRef = useRef(null)
  const abortRef = useRef(null)
  const flushRef = useRef(0)
  const skipLoadRef = useRef(null)
  const discardRef = useRef(false)

  const activeConversation = conversations.find((item) => item.id === activeId) || null

  /* ------------------------------ 数据加载 ------------------------------ */
  const loadConversations = useCallback(async () => {
    try {
      setConversations(await request('/conversations'))
    } catch (err) {
      setError(err.message)
    }
  }, [])

  const loadMessages = useCallback(
    async (id, { silent = false } = {}) => {
      if (!id) {
        setMessages([])
        return
      }
      if (!silent) setLoadingMessages(true)
      try {
        setMessages(await request(`/conversations/${id}/messages`))
      } catch (err) {
        if (err.status === 404) {
          setError('会话不存在或已被删除')
          navigate('/chat', { replace: true })
        } else {
          setError(err.message)
        }
      } finally {
        if (!silent) setLoadingMessages(false)
      }
    },
    [navigate],
  )

  useEffect(() => {
    loadConversations()
  }, [loadConversations])

  useEffect(() => {
    let cancelled = false
    request('/models')
      .then((data) => {
        if (cancelled) return
        setModels(data)
        setModel((prev) => (data.some((item) => item.id === prev) ? prev : data[0]?.id || prev))
      })
      .catch((err) => {
        if (!cancelled) setError(err.message)
      })
    return () => {
      cancelled = true
    }
  }, [])

  useEffect(() => {
    if (!activeId) {
      setMessages([])
      return
    }
    if (skipLoadRef.current === activeId) {
      skipLoadRef.current = null
      return
    }
    loadMessages(activeId)
  }, [activeId, loadMessages])

  useEffect(() => {
    if (!activeId) return
    const conversation = conversations.find((item) => item.id === activeId)
    if (conversation?.model && !sending) setModel(conversation.model)
  }, [activeId, conversations, sending])

  useEffect(() => {
    localStorage.setItem(MODEL_KEY, model)
  }, [model])

  useEffect(() => {
    localStorage.setItem(THINKING_KEY, String(thinking))
  }, [thinking])

  useEffect(() => {
    localStorage.setItem(SEARCH_KEY, String(webSearch))
  }, [webSearch])

  useEffect(
    () => () => {
      abortRef.current?.abort()
      if (flushRef.current) window.clearTimeout(flushRef.current)
    },
    [],
  )

  /* ------------------------------ 流式输出 ------------------------------ */
  function scheduleFlush() {
    if (flushRef.current) return
    flushRef.current = window.setTimeout(() => {
      flushRef.current = 0
      if (streamRef.current) setStreaming({ ...streamRef.current })
    }, 60)
  }

  function finishMessage(data = {}, { reload = false } = {}) {
    const state = streamRef.current
    if (!state) return
    if (flushRef.current) {
      window.clearTimeout(flushRef.current)
      flushRef.current = 0
    }
    const finalMessage = {
      id: data.message_id || state.messageId || `local-${Date.now()}`,
      role: 'assistant',
      content: state.content,
      reasoning_content: state.reasoning || null,
      status: state.status,
      model: state.model,
      annotations: state.sources.length ? { sources: state.sources } : null,
      usage: data.usage || null,
      created_at: new Date().toISOString(),
      duration_ms: Date.now() - state.startedAt,
      error: state.error || '',
    }
    setMessages((prev) => [...prev, finalMessage])
    setStreaming(null)
    streamRef.current = null
    loadConversations()
    if (reload && state.conversationId) {
      window.setTimeout(() => loadMessages(state.conversationId, { silent: true }), 400)
    }
  }

  const send = useCallback(
    async (text) => {
      if (!text.trim() || sending) return
      setError('')
      const tempUser = {
        id: `pending-${Date.now()}`,
        role: 'user',
        content: text,
        status: 'completed',
        created_at: new Date().toISOString(),
      }
      setMessages((prev) => [...prev, tempUser])
      setDraft('')
      setSending(true)

      const controller = new AbortController()
      abortRef.current = controller
      const state = {
        conversationId: activeId,
        messageId: null,
        content: '',
        reasoning: '',
        sources: [],
        searchEvents: [],
        status: 'streaming',
        startedAt: Date.now(),
        model,
        error: '',
      }
      streamRef.current = state
      setStreaming({ ...state })

      try {
        await streamChat(
          {
            conversation_id: activeId,
            content: text,
            model,
            thinking,
            web_search: webSearch,
          },
          {
            signal: controller.signal,
            onEvent: (name, data) => {
              if (name === 'start') {
                state.conversationId = data.conversation_id
                state.messageId = data.assistant_message_id
                state.model = data.model || state.model
                if (!activeId) {
                  skipLoadRef.current = data.conversation_id
                  navigate(`/chat/${data.conversation_id}`, { replace: true })
                }
                loadConversations()
                scheduleFlush()
              } else if (name === 'thinking') {
                state.reasoning += data.delta || ''
                scheduleFlush()
              } else if (name === 'content') {
                state.content += data.delta || ''
                scheduleFlush()
              } else if (name === 'search') {
                state.searchEvents = [...state.searchEvents, data]
                if (data.type === 'search_completed' && Array.isArray(data.sources)) {
                  state.sources = mergeSources(state.sources, data.sources)
                }
                if (data.call?.sources) {
                  state.sources = mergeSources(state.sources, data.call.sources)
                }
                scheduleFlush()
              } else if (name === 'done') {
                if (Array.isArray(data.sources) && data.sources.length) {
                  state.sources = mergeSources(state.sources, data.sources)
                }
                state.status = 'completed'
                finishMessage(data)
              } else if (name === 'error') {
                state.status = 'error'
                state.error = data.message || '生成失败，请稍后重试'
                setError(state.error)
                finishMessage({ message_id: data.message_id })
              }
            },
          },
        )
      } catch (err) {
        if (err.name === 'AbortError') {
          if (discardRef.current) {
            discardRef.current = false
          } else {
            state.status = 'stopped'
            finishMessage({}, { reload: true })
          }
        } else {
          state.status = 'error'
          state.error = err.message || '请求失败，请稍后重试'
          setError(state.error)
          finishMessage({})
        }
      } finally {
        abortRef.current = null
        setSending(false)
      }
    },
    [activeId, sending, model, thinking, webSearch, navigate, loadConversations, loadMessages],
  )

  function abortStream({ discard = false } = {}) {
    discardRef.current = discard
    abortRef.current?.abort()
    abortRef.current = null
    if (discard) {
      streamRef.current = null
      setStreaming(null)
      setSending(false)
    }
  }

  /* ------------------------------ 交互 ------------------------------ */
  function handleNewChat() {
    abortStream({ discard: true })
    setSidebarOpen(false)
    setDraft('')
    navigate('/chat')
  }

  function handleSelect(id) {
    setSidebarOpen(false)
    if (id === activeId) return
    abortStream({ discard: true })
    navigate(`/chat/${id}`)
  }

  async function handleRename(id, title) {
    try {
      const updated = await request(`/conversations/${id}`, { method: 'PATCH', body: { title } })
      setConversations((prev) => prev.map((item) => (item.id === id ? updated : item)))
    } catch (err) {
      setError(err.message)
    }
  }

  async function handleDelete() {
    const target = deleteTarget
    setDeleteTarget(null)
    if (!target) return
    try {
      await request(`/conversations/${target.id}`, { method: 'DELETE' })
      setConversations((prev) => prev.filter((item) => item.id !== target.id))
      if (target.id === activeId) {
        abortStream({ discard: true })
        navigate('/chat', { replace: true })
      }
    } catch (err) {
      setError(err.message)
    }
  }

  async function handleModelChange(nextModel) {
    setModel(nextModel)
    if (!activeId) return
    try {
      const updated = await request(`/conversations/${activeId}`, {
        method: 'PATCH',
        body: { model: nextModel },
      })
      setConversations((prev) => prev.map((item) => (item.id === activeId ? updated : item)))
    } catch (err) {
      setError(err.message)
    }
  }

  const currentModel = models.find((item) => item.id === model)
  const showEmpty = !messages.length && !streaming && !loadingMessages

  return (
    <div className="chat-layout">
      <Sidebar
        conversations={conversations}
        activeId={activeId}
        user={user}
        open={sidebarOpen}
        onSelect={handleSelect}
        onNew={handleNewChat}
        onRename={handleRename}
        onDelete={(conversation) => setDeleteTarget(conversation)}
        onLogout={logout}
        onClose={() => setSidebarOpen(false)}
      />

      <main className="chat-main">
        <header className="chat-header">
          <button className="icon-btn menu-btn" onClick={() => setSidebarOpen(true)} aria-label="打开会话列表">
            ☰
          </button>
          <ModelSelector models={models} value={model} onChange={handleModelChange} disabled={sending} />
          <span className="header-title">{activeConversation?.title || '新对话'}</span>
        </header>

        {error ? (
          <div className="banner" role="alert">
            <span>{error}</span>
            <button type="button" onClick={() => setError('')} aria-label="关闭提示">
              ✕
            </button>
          </div>
        ) : null}

        <div className="chat-body">
          {showEmpty ? (
            <EmptyState onPick={setDraft} />
          ) : loadingMessages ? (
            <p className="composer-hint">正在加载消息…</p>
          ) : (
            <MessageList messages={messages} streaming={streaming} />
          )}
        </div>

        <Composer
          value={draft}
          onChange={setDraft}
          onSend={send}
          onStop={() => abortStream()}
          streaming={sending}
          thinking={thinking}
          webSearch={webSearch}
          onToggleThinking={() => setThinking((prev) => !prev)}
          onToggleWebSearch={() => setWebSearch((prev) => !prev)}
          modelHint={currentModel?.name}
        />
      </main>

      {deleteTarget ? (
        <ConfirmDialog
          title="删除会话"
          description={`确定删除「${deleteTarget.title}」吗？该会话中的所有消息将一并删除，且不可恢复。`}
          confirmText="删除"
          onConfirm={handleDelete}
          onCancel={() => setDeleteTarget(null)}
        />
      ) : null}
    </div>
  )
}
