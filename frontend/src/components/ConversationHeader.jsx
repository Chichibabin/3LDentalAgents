import { DeveloperModeToggle } from './DeveloperModeToggle'

export function ConversationHeader({ developerMode, setDeveloperMode, onNewConversation }) {
  return (
    <header className="conversation-header">
      <div>
        <p className="eyebrow">口腔健康助手</p>
        <h1>口腔医疗问诊助手</h1>
        <p className="muted">你可以在这里描述牙痛、肿胀、术后恢复等问题，系统会逐步收集信息并给出分诊建议。</p>
      </div>
      <div className="header-actions">
        <DeveloperModeToggle enabled={developerMode} onChange={setDeveloperMode} />
        <button type="button" onClick={onNewConversation}>新建对话</button>
      </div>
    </header>
  )
}
