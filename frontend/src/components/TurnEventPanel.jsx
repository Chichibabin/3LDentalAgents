function formatReadableEvent(event) {
  const parts = [event.title || event.agent, event.message]
  if (event.next_action) parts.push(`下一步：${event.next_action}`)
  return parts.join('。')
}

export function TurnEventPanel({ turn, developerMode, onToggle }) {
  const completed = turn.status === 'completed'
  return (
    <div className={`turn-event-panel ${turn.collapsed ? 'collapsed' : ''}`}>
      <button type="button" className="turn-event-header" onClick={() => onToggle(turn.turn_id)}>
        <div>
          <span className="event-kicker">处理过程</span>
          <strong>{completed ? '本轮处理过程已收起' : '系统正在处理这条问题'}</strong>
        </div>
        <span>{turn.collapsed ? '展开详情' : '收起详情'}</span>
      </button>
      {!turn.collapsed && (
        <div className="turn-event-body">
          {turn.events.map((event, index) => (
            <article key={`${event.timestamp}-${index}`} className={`event-card ${event.phase}`}>
              <div className="event-card-head">
                <strong>{event.agent}</strong>
                <span>{event.phase}</span>
              </div>
              <p>{formatReadableEvent(event)}</p>
              {developerMode && event.payload && Object.keys(event.payload).length > 0 && (
                <pre>{JSON.stringify(event.payload, null, 2)}</pre>
              )}
            </article>
          ))}
        </div>
      )}
    </div>
  )
}
