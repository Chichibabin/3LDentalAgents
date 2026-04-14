const agentLabels = {
  System: '系统',
  'Visual Tool': '视觉工具',
  'Router Agent': '意图解析',
  'Knowledge Tool': '知识工具',
  'Evidence Planner Agent': '证据评估',
  'Inquiry Agent': '追问生成',
  'Clinical Synthesis Agent': '综合研判',
  'Safety Guard Agent': '安全校验',
}

const phaseLabels = {
  start: '开始',
  update: '处理中',
  complete: '完成',
  error: '异常',
}

function cleanSentence(text) {
  return (text || '').replace(/[。！？；：，、.\s]+$/u, '').trim()
}

function formatReadableEvent(event) {
  const parts = [cleanSentence(event.title || event.agent), cleanSentence(event.message)].filter(Boolean)
  if (event.next_action) parts.push(`下一步：${cleanSentence(event.next_action)}`)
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
                <strong>{agentLabels[event.agent] || event.agent}</strong>
                <span>{phaseLabels[event.phase] || event.phase}</span>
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
