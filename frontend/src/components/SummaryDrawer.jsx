import { useState } from 'react'

export function SummaryDrawer({ summary }) {
  const [open, setOpen] = useState(true)
  return (
    <aside className={`summary-drawer ${open ? 'open' : 'closed'}`}>
      <button type="button" className="summary-toggle" onClick={() => setOpen(!open)}>
        {open ? '收起病情摘要' : '展开病情摘要'}
      </button>
      {open && (
        <div className="summary-content">
          <p className="eyebrow">病情摘要</p>
          <h2>本轮信息整理</h2>
          <pre>{JSON.stringify(summary || {}, null, 2)}</pre>
        </div>
      )}
    </aside>
  )
}
