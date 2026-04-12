import { DeveloperModeToggle } from './DeveloperModeToggle'

export function ConversationHeader({ developerMode, setDeveloperMode, title, summaryOpen, onToggleSummary }) {
  return (
    <header className="conversation-header compact">
      <div>
        <p className="eyebrow">在线问诊</p>
        <h1>{title || '新对话'}</h1>
      </div>
      <div className="header-actions">
        <DeveloperModeToggle enabled={developerMode} onChange={setDeveloperMode} />
        <button type="button" className="secondary" onClick={onToggleSummary}>
          {summaryOpen ? '收起病情摘要' : '展开病情摘要'}
        </button>
      </div>
    </header>
  )
}
