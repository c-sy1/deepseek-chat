const SUGGESTIONS = [
  { title: '用表格对比 SSE 与 WebSocket', hint: '了解两种推送协议的区别' },
  { title: '写一段 Python 异步流式输出示例', hint: '生成可直接运行的代码' },
  { title: '帮我制定一个两周的学习计划', hint: '拆解目标与每日任务' },
  { title: '今天有什么值得关注的科技新闻', hint: '试试开启联网搜索' },
]

export default function EmptyState({ onPick }) {
  return (
    <div className="empty-state">
      <div className="empty-badge" aria-hidden="true">
        DS
      </div>
      <h1>你好，我是 DeepSeek</h1>
      <p>有什么可以帮你？可以试试下面这些问题。</p>
      <div className="suggestion-grid">
        {SUGGESTIONS.map((item) => (
          <button key={item.title} type="button" className="suggestion" onClick={() => onPick(item.title)}>
            {item.title}
            <span>{item.hint}</span>
          </button>
        ))}
      </div>
    </div>
  )
}
