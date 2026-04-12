import { useState } from 'react'
import { ConversationHeader } from '../components/ConversationHeader'
import { ConversationSidebar } from '../components/ConversationSidebar'
import { MessageList } from '../components/MessageList'
import { SummaryDrawer } from '../components/SummaryDrawer'

export function ChatPage({ conversation, developerMode, setDeveloperMode, user, onLogout }) {
  const [message, setMessage] = useState('')
  const [summaryOpen, setSummaryOpen] = useState(true)
  const hasActiveConversation = Boolean(conversation.conversationId)

  const handleSubmit = async (event) => {
    event.preventDefault()
    const text = message.trim()
    if (!text) return
    await conversation.submit(text)
    setMessage('')
  }

  return (
    <div className={`workspace-shell ${summaryOpen ? 'summary-open' : 'summary-closed'}`}>
      <ConversationSidebar
        items={conversation.conversationList}
        activeId={conversation.conversationId}
        onSelect={conversation.openConversation}
        onDelete={conversation.removeConversation}
        onNewConversation={conversation.newConversation}
        user={user}
        onLogout={onLogout}
      />
      <main className="chat-workspace">
        <ConversationHeader
          developerMode={developerMode}
          setDeveloperMode={setDeveloperMode}
          title={conversation.conversationTitle || '未选择对话'}
          summaryOpen={summaryOpen}
          onToggleSummary={() => setSummaryOpen((value) => !value)}
        />
        <section className="chat-stage">
          <div className="chat-scroll-area">
            {hasActiveConversation ? (
              <MessageList
                turns={conversation.turns}
                developerMode={developerMode}
                onToggleTurn={conversation.toggleTurn}
                scrollTargetTurnId={conversation.scrollTargetTurnId}
              />
            ) : (
              <div className="empty-state">左侧点击一条历史记录，或新建一条新的对话后再开始提问。</div>
            )}
          </div>
          <form className="composer composer-docked" onSubmit={handleSubmit}>
            <textarea
              value={message}
              onChange={(e) => setMessage(e.target.value)}
              placeholder="例如：右下后牙这两天一喝冷水就疼，昨晚也开始隐隐作痛。"
              disabled={conversation.processing || !hasActiveConversation}
            />
            <div className="composer-actions">
              <p className="disclaimer">本系统仅提供健康信息支持与分诊建议，不能替代医生面诊、口内检查或影像检查。</p>
              <button type="submit" disabled={conversation.processing || !hasActiveConversation}>{conversation.processing ? '处理中...' : '发送问题'}</button>
            </div>
            {conversation.error ? <p className="error-text">{conversation.error}</p> : null}
          </form>
        </section>
      </main>
      <SummaryDrawer summary={conversation.summary} open={summaryOpen} />
    </div>
  )
}
