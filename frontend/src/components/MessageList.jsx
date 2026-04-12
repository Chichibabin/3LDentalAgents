import { useEffect, useRef } from 'react'
import { TurnEventPanel } from './TurnEventPanel'

export function MessageList({ turns, developerMode, onToggleTurn, scrollTargetTurnId }) {
  const assistantRefs = useRef({})

  useEffect(() => {
    if (!scrollTargetTurnId) return
    const target = assistantRefs.current[scrollTargetTurnId]
    if (target) {
      target.scrollIntoView({ behavior: 'smooth', block: 'end' })
    }
  }, [scrollTargetTurnId, turns])

  if (!turns.length) {
    return <div className="empty-state">先说说你现在的口腔问题，我们会在对话中一步步补齐关键信息。</div>
  }

  return (
    <div className="message-list">
      {turns.map((turn) => (
        <section key={turn.turn_id} className="turn-block">
          <div className="bubble user">
            <span className="bubble-role">你</span>
            {turn.images?.length ? (
              <div className="bubble-images">
                {turn.images.map((image) => (
                  <img key={image.image_id} src={image.url} alt={image.file_name} className="bubble-image" />
                ))}
              </div>
            ) : null}
            <p>{turn.user_message}</p>
          </div>
          <TurnEventPanel turn={turn} developerMode={developerMode} onToggle={onToggleTurn} />
          <div ref={(element) => { assistantRefs.current[turn.turn_id] = element }}>
            {turn.assistant_message ? (
              <div className="bubble assistant">
                <span className="bubble-role">问诊助手</span>
                <p>{turn.assistant_message}</p>
              </div>
            ) : (
              <div className="bubble assistant pending">
                <span className="bubble-role">问诊助手</span>
                <p>正在整理本轮建议...</p>
              </div>
            )}
          </div>
        </section>
      ))}
    </div>
  )
}
