import { useState } from 'react'
import { ConversationHeader } from '../components/ConversationHeader'
import { MessageList } from '../components/MessageList'
import { SummaryDrawer } from '../components/SummaryDrawer'

export function ChatPage({ conversation, developerMode, setDeveloperMode }) {
  const [message, setMessage] = useState('')

  const handleSubmit = async (event) => {
    event.preventDefault()
    const text = message.trim()
    if (!text) return
    await conversation.submit(text)
    setMessage('')
  }

  return (
    <div className="shell">
      <ConversationHeader
        conversationId={conversation.conversationId}
        developerMode={developerMode}
        setDeveloperMode={setDeveloperMode}
        onNewConversation={conversation.newConversation}
      />
      <div className="layout">
        <main className="chat-column">
          <section className="card chat-card">
            <div className="chat-card-head">
              <div>
                <p className="eyebrow">Conversation</p>
                <h2>问诊对话</h2>
              </div>
              <span className="badge">事件流嵌入聊天</span>
            </div>
            <MessageList turns={conversation.turns} developerMode={developerMode} onToggleTurn={conversation.toggleTurn} />
            <form className="composer" onSubmit={handleSubmit}>
              <textarea
                value={message}
                onChange={(e) => setMessage(e.target.value)}
                placeholder="例如：右下后槽牙这两天一喝冷水就疼，昨晚也疼。"
                disabled={conversation.processing}
              />
              <div className="composer-actions">
                <p className="disclaimer">本系统仅提供口腔健康信息支持与分诊建议，不能替代医生面诊、口内检查或影像检查。</p>
                <button type="submit" disabled={conversation.processing}>{conversation.processing ? '处理中...' : '发送'}</button>
              </div>
            </form>
            {conversation.error ? <p className="error-text">{conversation.error}</p> : null}
          </section>
        </main>
        <SummaryDrawer summary={conversation.summary} />
      </div>
    </div>
  )
}
