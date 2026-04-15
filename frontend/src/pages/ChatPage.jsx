import { useEffect, useRef, useState } from 'react'
import { ConversationHeader } from '../components/ConversationHeader'
import { ConversationSidebar } from '../components/ConversationSidebar'
import { MessageList } from '../components/MessageList'
import { SummaryDrawer } from '../components/SummaryDrawer'

export function ChatPage({ conversation, developerMode, setDeveloperMode, user, onLogout }) {
  const [message, setMessage] = useState('')
  const [summaryOpen, setSummaryOpen] = useState(true)
  const [uploading, setUploading] = useState(false)
  const hasActiveConversation = Boolean(conversation.conversationId)
  const fileInputRef = useRef(null)

  useEffect(() => {
    setMessage('')
  }, [conversation.conversationId])

  const handleSubmit = async (event) => {
    event.preventDefault()
    const text = message.trim()
    if (!text && !conversation.pendingImages.length) return
    await conversation.submit(text || '请结合我上传的图片一起分析。', conversation.pendingImages.map((image) => image.image_id))
    setMessage('')
  }

  const handlePickImage = () => fileInputRef.current?.click()

  const handleImageChange = async (event) => {
    const files = Array.from(event.target.files || [])
    if (!files.length) return
    setUploading(true)
    try {
      await conversation.uploadImages(files)
    } finally {
      setUploading(false)
      event.target.value = ''
    }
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
          onExport={conversation.exportCurrentConversation}
          exportDisabled={!hasActiveConversation}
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
            <input ref={fileInputRef} type="file" accept="image/*" multiple hidden onChange={handleImageChange} />
            {conversation.pendingImages.length ? (
              <div className="composer-image-strip">
                {conversation.pendingImages.map((image) => (
                  <div key={image.image_id} className="composer-image-card">
                    <img src={`${image.url}`} alt={image.file_name} className="composer-image-preview" />
                    <div className="composer-image-meta">
                      <span>{image.file_name}</span>
                      <button type="button" className="history-delete" onClick={() => conversation.removePendingImage(image.image_id)}>移除</button>
                    </div>
                  </div>
                ))}
              </div>
            ) : null}
            <textarea
              value={message}
              onChange={(e) => setMessage(e.target.value)}
              placeholder="例如：右下后牙这两天一喝冷水就疼，昨晚也开始隐隐作痛。也可以先上传一张口腔图片。"
              disabled={conversation.processing || !hasActiveConversation}
            />
            <div className="composer-actions">
              <p className="disclaimer">本系统仅提供健康信息支持与分诊建议，不能替代医生面诊、口内检查或影像检查。</p>
              <div className="composer-action-buttons">
                <button type="button" className="secondary" onClick={handlePickImage} disabled={conversation.processing || !hasActiveConversation || uploading}>
                  {uploading ? '上传中...' : '上传图片'}
                </button>
                <button type="submit" disabled={conversation.processing || !hasActiveConversation || uploading}>
                  {conversation.processing ? '处理中...' : '发送问题'}
                </button>
              </div>
            </div>
            {conversation.error ? <p className="error-text">{conversation.error}</p> : null}
          </form>
        </section>
      </main>
      <SummaryDrawer
        summary={conversation.summary}
        open={summaryOpen}
        subject={conversation.subject}
        onChangeSubject={conversation.changeSubject}
        onCreateSubject={conversation.createSubject}
      />
    </div>
  )
}
