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

function formatValue(label, value) {
  if (label === '当前问诊类型') return intentLabels[value] || value
  if (label === '当前处理状态') return decisionLabels[value] || value
  if (label === '风险提示等级') return riskLabels[value] || value
  return value
}

function SummaryField({ label, value }) {
  if (!value || (Array.isArray(value) && value.length === 0)) return null
  return (
    <div className="summary-field">
      <span>{label}</span>
      <strong>{Array.isArray(value) ? value.join('、') : formatValue(label, String(value))}</strong>
    </div>
  )
}

export function SummaryDrawer({ summary, open }) {
  if (!open) return null

  return (
    <aside className="summary-drawer open">
      <div className="summary-content summary-panel">
        <p className="eyebrow">病情摘要</p>
        <h2 className="summary-title">当前整理结果</h2>
        <div className="summary-scroll">
          <SummaryField label="当前问诊类型" value={summary.intent} />
          <SummaryField label="当前处理状态" value={summary.decision} />
          <SummaryField label="风险提示等级" value={summary.risk_level} />
          <SummaryField label="还需补充的信息" value={summary.missing_evidence} />
          <SummaryField label="护理建议" value={summary.care_plan} />
          <SummaryField label="需要警惕的情况" value={summary.warning_signs} />
        </div>
      </div>
    </aside>
  )
}
