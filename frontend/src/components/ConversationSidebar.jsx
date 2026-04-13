export function ConversationSidebar({ items, activeId, onSelect, onDelete, onNewConversation, user, onLogout }) {
  const handleDelete = async (event, id) => {
    event.stopPropagation()
    const confirmed = window.confirm('确认删除这条记录吗？删除后将无法恢复。')
    if (!confirmed) return
    await onDelete(id)
  }

  return (
    <aside className="sidebar">
      <div className="sidebar-head">
        <div>
          <p className="eyebrow">会话历史</p>
          <h2>历史记录</h2>
        </div>
        <button type="button" onClick={onNewConversation}>新建</button>
      </div>
      <div className="sidebar-list">
        {items.map((item) => {
          // 限制标题和预览最大长度
          const maxTitleLength = 13;
          const maxPreviewLength = 16;
          const title = (item.title || '新对话').length > maxTitleLength
            ? (item.title || '新对话').slice(0, maxTitleLength) + '...'
            : (item.title || '新对话');
          const preview = (item.last_preview || '尚未开始对话').length > maxPreviewLength
            ? (item.last_preview || '尚未开始对话').slice(0, maxPreviewLength) + '...'
            : (item.last_preview || '尚未开始对话');
          return (
            <article
              key={item.id}
              className={item.id === activeId ? 'history-item active' : 'history-item'}
            >
              <div className="history-item-head">
                <strong className="history-title" title={item.title || '新对话'}>{title}</strong>
                <button type="button" className="history-delete" onClick={(event) => handleDelete(event, item.id)}>删除</button>
              </div>
              <button type="button" className="history-open" onClick={() => onSelect(item.id)}>
                <span className="history-preview" title={item.last_preview || '尚未开始对话'}>{preview}</span>
              </button>
            </article>
          );
        })}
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
