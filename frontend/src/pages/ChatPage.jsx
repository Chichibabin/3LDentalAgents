import { useState } from 'react'
import { ConversationHeader } from '../components/ConversationHeader'
import { ConversationSidebar } from '../components/ConversationSidebar'
import { MessageList } from '../components/MessageList'
import { SummaryDrawer } from '../components/SummaryDrawer'

export function ChatPage({ conversation, developerMode, setDeveloperMode, user, onLogout }) {
  const [message, setMessage] = useState('')

  const handleSubmit = async (event) => {
    event.preventDefault()
    const text = message.trim()
    if (!text) return
    await conversation.submit(text)
    setMessage('')
  }

  return (
    <div className="workspace-shell">
      <ConversationSidebar
        items={conversation.conversationList}
        activeId={conversation.conversationId}
        onSelect={conversation.openConversation}
        onNewConversation={conversation.newConversation}
        user={user}
        onLogout={onLogout}
      />
      <main className="chat-workspace">
        <ConversationHeader
          developerMode={developerMode}
          setDeveloperMode={setDeveloperMode}
          onNewConversation={conversation.newConversation}
          title={conversation.conversationTitle}
        />
        <section className="chat-stage">
          <div className="chat-scroll-area">
            <MessageList
              turns={conversation.turns}
              developerMode={developerMode}
              onToggleTurn={conversation.toggleTurn}
              scrollTargetTurnId={conversation.scrollTargetTurnId}
            />
          </div>
          <form className="composer composer-docked" onSubmit={handleSubmit}>
            <textarea
              value={message}
              onChange={(e) => setMessage(e.target.value)}
              placeholder="例如：右下后牙这两天一喝冷水就疼，昨晚也开始隐隐作痛。"
              disabled={conversation.processing}
            />
            <div className="composer-actions">
              <p className="disclaimer">本系统仅提供健康信息支持与分诊建议，不能替代医生面诊、口内检查或影像检查。</p>
              <button type="submit" disabled={conversation.processing}>{conversation.processing ? '处理中...' : '发送问题'}</button>
            </div>
            {conversation.error ? <p className="error-text">{conversation.error}</p> : null}
          </form>
        </section>
      </main>
      <SummaryDrawer summary={conversation.summary} />
    </div>
  )
}
