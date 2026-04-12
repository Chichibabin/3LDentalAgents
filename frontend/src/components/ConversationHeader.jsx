import { DeveloperModeToggle } from './DeveloperModeToggle'

export function ConversationHeader({ conversationId, developerMode, setDeveloperMode, onNewConversation }) {
  return (
    <header className="conversation-header">
      <div>
        <p className="eyebrow">Oral Agent</p>
        <h1>口腔医疗多智能体问诊原型</h1>
        <p className="muted">聊天内嵌事件流、自动折叠过程卡片、前后端彻底分离的 React 版本。</p>
      </div>
      <div className="header-actions">
        <div className="conversation-meta">
          <span className="meta-label">会话 ID</span>
          <code>{conversationId || '创建中...'}</code>
        </div>
        <DeveloperModeToggle enabled={developerMode} onChange={setDeveloperMode} />
        <button type="button" onClick={onNewConversation}>新建会话</button>
      </div>
    </header>
  )
}
