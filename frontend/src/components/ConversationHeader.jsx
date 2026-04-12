import { DeveloperModeToggle } from './DeveloperModeToggle'

export function ConversationHeader({ developerMode, setDeveloperMode, onNewConversation, title }) {
  return (
    <header className="conversation-header compact">
      <div>
        <p className="eyebrow">在线问诊</p>
        <h1>{title || '新对话'}</h1>
      </div>
      <div className="header-actions">
        <DeveloperModeToggle enabled={developerMode} onChange={setDeveloperMode} />
        <button type="button" className="secondary" onClick={onNewConversation}>新建对话</button>
      </div>
    </header>
  )
}
