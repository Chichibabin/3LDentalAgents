const intentLabels = {
  symptom_assessment: '症状分诊',
  treatment_decision: '治疗方案咨询',
  post_op_guidance: '术后恢复观察',
  prevention_or_sensitivity: '护理与敏感管理',
  unclear_or_non_oral: '待进一步澄清',
}

const decisionLabels = {
  ask_followup: '继续补充关键信息',
  provide_guidance: '已可给出初步建议',
  escalate: '需要优先处理',
}

const riskLabels = {
  low: '低风险',
  medium: '中等风险',
  high: '高风险',
  emergency: '急症风险',
}

function displayIntent(value) {
  return intentLabels[value] || value || '待分析'
}

function displayDecision(value) {
  return decisionLabels[value] || value || '处理中'
}

function displayRisk(value) {
  return riskLabels[value] || value || '未评估'
}

function SummaryChip({ label, value, tone = 'neutral' }) {
  return (
    <div className={`summary-chip ${tone}`}>
      <span>{label}</span>
      <strong>{value}</strong>
    </div>
  )
}

function SummaryListCard({ title, items }) {
  if (!items || items.length === 0) return null
  return (
    <section className="summary-card">
      <header className="summary-card-head">
        <h3>{title}</h3>
      </header>
      <div className="summary-list">
        {items.map((item, index) => (
          <p key={`${title}-${index}`}>{item}</p>
        ))}
      </div>
    </section>
  )
}

export function SummaryDrawer({ summary, open }) {
  if (!open) return null

  const supplemental = [
    summary.intent_reason,
    summary.clinical_summary,
  ].filter(Boolean)
  const visualObservations = (summary.visual_observations || [])
    .map((item) => item.visual_summary)
    .filter(Boolean)

  return (
    <aside className="summary-drawer open">
      <div className="summary-content summary-panel">
        <div className="summary-top">
          <p className="eyebrow">病情摘要</p>
          <h2 className="summary-title">当前整理结果</h2>
          <div className="summary-chip-grid">
            <SummaryChip label="问诊类型" value={displayIntent(summary.intent)} tone="blue" />
            <SummaryChip label="当前状态" value={displayDecision(summary.decision)} tone="slate" />
            <SummaryChip label="风险等级" value={displayRisk(summary.risk_level)} tone="amber" />
          </div>
        </div>
        <div className="summary-scroll">
          <SummaryListCard title="还需补充的信息" items={summary.missing_evidence || []} />
          <SummaryListCard title="图片观察结果" items={visualObservations} />
          <SummaryListCard title="护理建议" items={summary.care_plan || []} />
          <SummaryListCard title="需要警惕的情况" items={summary.warning_signs || []} />
          <SummaryListCard title="补充说明" items={supplemental} />
        </div>
      </div>
    </aside>
  )
}
