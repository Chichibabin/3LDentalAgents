import { useState } from 'react'

function SummaryField({ label, value }) {
  if (!value || (Array.isArray(value) && value.length === 0)) return null
  return (
    <div className="summary-field">
      <span>{label}</span>
      <strong>{Array.isArray(value) ? value.join('、') : String(value)}</strong>
    </div>
  )
}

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
          <h2>当前整理结果</h2>
          <SummaryField label="意图路径" value={summary.intent} />
          <SummaryField label="处理决策" value={summary.decision} />
          <SummaryField label="风险等级" value={summary.risk_level} />
          <SummaryField label="主要缺口" value={summary.missing_evidence} />
          <SummaryField label="护理建议" value={summary.care_plan} />
          <SummaryField label="警惕信号" value={summary.warning_signs} />
        </div>
      )}
    </aside>
  )
}
