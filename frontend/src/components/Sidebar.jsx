import { useState } from 'react'
import BrandMark from './BrandMark'
import { groupConversations, truncate } from '../utils/format'

export default function Sidebar({
  conversations,
  activeId,
  user,
  open,
  onSelect,
  onNew,
  onRename,
  onDelete,
  onLogout,
  onClose,
}) {
  const [renamingId, setRenamingId] = useState(null)
  const [editingTitle, setEditingTitle] = useState('')
  const groups = groupConversations(conversations)

  function startRename(conversation) {
    setRenamingId(conversation.id)
    setEditingTitle(conversation.title)
  }

  function submitRename() {
    if (renamingId == null) return
    const title = editingTitle.trim()
    if (title && title !== conversations.find((item) => item.id === renamingId)?.title) {
      onRename(renamingId, title)
    }
    setRenamingId(null)
  }

  return (
    <>
      {open ? <div className="sidebar-mask" onClick={onClose} aria-hidden="true" /> : null}
      <aside className={`sidebar${open ? ' open' : ''}`} aria-label="会话列表">
        <div className="sidebar-head">
          <BrandMark />
          <button className="icon-btn" onClick={onClose} aria-label="关闭会话列表">
            ✕
          </button>
        </div>

        <button className="new-chat" onClick={onNew}>
          ＋ 新建会话
        </button>

        <div className="conv-scroll">
          {groups.length === 0 ? (
            <p className="conv-group-label">还没有会话，先发一条消息吧</p>
          ) : null}
          {groups.map((group) => (
            <div key={group.label}>
              <div className="conv-group-label">{group.label}</div>
              {group.items.map((conversation) => (
                <div
                  key={conversation.id}
                  className={`conv-item${conversation.id === activeId ? ' active' : ''}`}
                  onClick={() => {
                    if (renamingId === conversation.id) return
                    onSelect(conversation.id)
                  }}
                  role="button"
                  tabIndex={0}
                  onKeyDown={(event) => {
                    if (event.key === 'Enter' && renamingId !== conversation.id) {
                      onSelect(conversation.id)
                    }
                  }}
                >
                  {renamingId === conversation.id ? (
                    <input
                      className="rename-input"
                      value={editingTitle}
                      autoFocus
                      maxLength={60}
                      onChange={(event) => setEditingTitle(event.target.value)}
                      onBlur={submitRename}
                      onKeyDown={(event) => {
                        if (event.key === 'Enter') submitRename()
                        if (event.key === 'Escape') setRenamingId(null)
                      }}
                    />
                  ) : (
                    <>
                      <span className="conv-title">{truncate(conversation.title, 16)}</span>
                      <span className="conv-actions">
                        <button
                          type="button"
                          title="重命名"
                          aria-label={`重命名 ${conversation.title}`}
                          onClick={(event) => {
                            event.stopPropagation()
                            startRename(conversation)
                          }}
                        >
                          ✎
                        </button>
                        <button
                          type="button"
                          title="删除"
                          aria-label={`删除 ${conversation.title}`}
                          onClick={(event) => {
                            event.stopPropagation()
                            onDelete(conversation)
                          }}
                        >
                          🗑
                        </button>
                      </span>
                    </>
                  )}
                </div>
              ))}
            </div>
          ))}
        </div>

        <div className="sidebar-foot">
          <span className="user-avatar">{(user?.username || 'U').slice(0, 1).toUpperCase()}</span>
          <span className="user-name">{user?.username || '未登录'}</span>
          <button className="logout-btn" onClick={onLogout}>
            退出
          </button>
        </div>
      </aside>
    </>
  )
}
