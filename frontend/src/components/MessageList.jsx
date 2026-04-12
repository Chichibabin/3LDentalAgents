import { TurnEventPanel } from './TurnEventPanel'

export function MessageList({ turns, developerMode, onToggleTurn }) {
  if (!turns.length) {
    return <div className="empty-state">先输入一个口腔医疗问题，我们会实时展示多智能体问诊过程。</div>
  }

  return (
    <div className="message-list">
      {turns.map((turn) => (
        <section key={turn.turn_id} className="turn-block">
          <div className="bubble user">
            <span className="bubble-role">你</span>
            <p>{turn.user_message}</p>
          </div>
          <TurnEventPanel turn={turn} developerMode={developerMode} onToggle={onToggleTurn} />
          {turn.assistant_message ? (
            <div className="bubble assistant">
              <span className="bubble-role">系统</span>
              <p>{turn.assistant_message}</p>
            </div>
          ) : (
            <div className="bubble assistant pending">
              <span className="bubble-role">系统</span>
              <p>正在生成最终回复...</p>
            </div>
          )}
        </section>
      ))}
    </div>
  )
}
