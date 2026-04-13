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

function ImagePreviewCard({ images }) {
  if (!images || images.length === 0) return null
  return (
    <section className="summary-card">
      <header className="summary-card-head">
        <h3>相关图片</h3>
      </header>
      <div className="summary-image-grid">
        {images.map((image, index) => (
          <figure key={`${image.image_id || image.url || 'image'}-${index}`} className="summary-image-card">
            <img src={image.url || image.image_url} alt={image.file_name || `图片 ${index + 1}`} className="summary-image-preview" />
            <figcaption>{image.file_name || `图片 ${index + 1}`}</figcaption>
          </figure>
        ))}
      </div>
    </section>
  )
}

function VisualObservationCard({ item, index }) {
  if (!item) return null
  const visibleSigns = item.visible_signs?.length ? item.visible_signs : item.findings || []
  const limitations = item.limitations || []
  const confidenceLabel = {
    low: '低',
    medium: '中',
    high: '高',
  }[item.confidence] || '未标注'

  return (
    <section className="summary-card visual-card">
      <header className="summary-card-head visual-card-head">
        <div>
          <h3>{`图片观察 ${index + 1}`}</h3>
          <p className="muted">{item.image_conclusion || item.visual_summary || '已完成图像观察'}</p>
        </div>
        <span className="visual-confidence">{`置信度 ${confidenceLabel}`}</span>
      </header>
      <div className="visual-card-grid">
        <div className="visual-card-section">
          <span className="visual-card-label">图像结论</span>
          <p>{item.image_conclusion || item.visual_summary || '暂无结构化结论'}</p>
        </div>
        <div className="visual-card-section">
          <span className="visual-card-label">可见征象</span>
          {visibleSigns.length ? (
            <div className="summary-list compact">
              {visibleSigns.map((entry, entryIndex) => <p key={`sign-${index}-${entryIndex}`}>{entry}</p>)}
            </div>
          ) : (
            <p className="muted">暂无可直接归纳的可见征象</p>
          )}
        </div>
        <div className="visual-card-section">
          <span className="visual-card-label">局限性</span>
          {limitations.length ? (
            <div className="summary-list compact warning">
              {limitations.map((entry, entryIndex) => <p key={`limit-${index}-${entryIndex}`}>{entry}</p>)}
            </div>
          ) : (
            <p className="muted">本次图像观察仅作为辅助证据，仍需结合问诊和面诊检查。</p>
          )}
        </div>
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
  const visualObservations = summary.visual_observations || []
  const imageReferences = summary.image_references?.length
    ? summary.image_references
    : visualObservations
        .filter((item) => item.image_url)
        .map((item, index) => ({
          image_id: item.image_id || `visual-${index}`,
          url: item.image_url,
          file_name: item.image_id ? `图片 ${item.image_id}` : `图片 ${index + 1}`,
        }))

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
          <ImagePreviewCard images={imageReferences} />
          {visualObservations.map((item, index) => <VisualObservationCard key={`${item.image_id || 'visual'}-${index}`} item={item} index={index} />)}
          <SummaryListCard title="护理建议" items={summary.care_plan || []} />
          <SummaryListCard title="需要警惕的情况" items={summary.warning_signs || []} />
          <SummaryListCard title="补充说明" items={supplemental} />
        </div>
      </div>
    </aside>
  )
}
