export function ConversationSidebar({ items, activeId, onSelect, onNewConversation, user, onLogout }) {
  return (
    <aside className="sidebar">
      <div className="sidebar-head">
        <div>
          <p className="eyebrow">会话历史</p>
          <h2>问诊记录</h2>
        </div>
        <button type="button" onClick={onNewConversation}>新建</button>
      </div>
      <div className="sidebar-list">
        {items.map((item) => (
          <button
            key={item.id}
            type="button"
            className={item.id === activeId ? 'history-item active' : 'history-item'}
            onClick={() => onSelect(item.id)}
          >
            <strong>{item.title || '新对话'}</strong>
            <span>{item.last_preview || '尚未开始对话'}</span>
          </button>
        ))}
      </div>
      <div className="sidebar-foot">
        <div>
          <strong>{user?.username || '已登录用户'}</strong>
          <p className="muted">历史记录已为你自动保存</p>
        </div>
        <button type="button" className="secondary" onClick={onLogout}>退出</button>
      </div>
    </aside>
  )
}
