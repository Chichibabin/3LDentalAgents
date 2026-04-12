import { useState } from 'react'

export function SummaryDrawer({ summary }) {
  const [open, setOpen] = useState(true)
  return (
    <aside className={`summary-drawer ${open ? 'open' : 'closed'}`}>
      <button type="button" className="summary-toggle" onClick={() => setOpen(!open)}>
        {open ? '收起摘要' : '展开摘要'}
      </button>
      {open && (
        <div className="summary-content">
          <p className="eyebrow">Summary</p>
          <h2>结构化病情摘要</h2>
          <pre>{JSON.stringify(summary || {}, null, 2)}</pre>
        </div>
      )}
    </aside>
  )
}
