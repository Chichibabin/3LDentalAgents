import { DeveloperModeToggle } from './DeveloperModeToggle'

export function ConversationHeader({
  developerMode,
  setDeveloperMode,
  title,
  summaryOpen,
  onToggleSummary,
  onExport,
  exportDisabled,
}) {
  // 限制标题长度，优先给右侧操作按钮留空间
  const maxTitleLength = 20;
  const displayTitle = (title || '新对话').length > maxTitleLength
    ? (title || '新对话').slice(0, maxTitleLength) + '...'
    : (title || '新对话');
  return (
    <header className="conversation-header compact">
      <div className="header-main">
        <p className="eyebrow">在线问诊</p>
        <h1 className="header-title" title={title || '新对话'}>
          {displayTitle}
        </h1>
      </div>
      <div className="header-actions">
        <DeveloperModeToggle enabled={developerMode} onChange={setDeveloperMode} />
        <button type="button" className="secondary" onClick={onExport} disabled={exportDisabled}>
          导出完整记录
        </button>
        <button type="button" className="secondary" onClick={onToggleSummary}>
          {summaryOpen ? '收起病情摘要' : '展开病情摘要'}
        </button>
      </div>
    </header>
  )
}
