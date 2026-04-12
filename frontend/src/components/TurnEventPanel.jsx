function formatReadableEvent(event) {
  const lead = event.title ? `${event.title}` : event.agent
  const next = event.next_action ? ` 下一步：${event.next_action}` : ''
  return `${lead}：${event.message}${next}`
}

export function TurnEventPanel({ turn, developerMode, onToggle }) {
  const completed = turn.status === 'completed'
  return (
    <div className={`turn-event-panel ${turn.collapsed ? 'collapsed' : ''}`}>
      <button type="button" className="turn-event-header" onClick={() => onToggle(turn.turn_id)}>
        <div>
          <span className="event-kicker">智能体工作流</span>
          <strong>{completed ? '本轮过程已完成并自动折叠' : '正在实时执行中'}</strong>
        </div>
        <span>{turn.collapsed ? '展开' : '收起'}</span>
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
