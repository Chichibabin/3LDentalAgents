import { useMemo, useState } from 'react'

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

function VisualObservationCard({ item, image, index, onPreview }) {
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
      {image ? (
        <figure className="visual-card-preview">
          <button
            type="button"
            className="visual-card-image-button"
            onClick={() => onPreview(image)}
            aria-label={`放大查看${image.file_name || `图片 ${index + 1}`}`}
          >
            <img
              src={image.url || image.image_url}
              alt={image.file_name || `图片 ${index + 1}`}
              className="summary-image-preview visual-card-image"
            />
          </button>
          <figcaption>{image.file_name || `图片 ${index + 1}`}</figcaption>
        </figure>
      ) : null}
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

function KnowledgeEvidenceCard({ item, index }) {
  if (!item) return null
  const confidenceLabel = {
    low: '低',
    medium: '中',
    high: '高',
  }[item.confidence] || '未标注'
  const entities = item.resolved_entities || []
  const relations = item.resolved_relations || []
  const limitations = item.limitations || []

  return (
    <section className="summary-card knowledge-card">
      <header className="summary-card-head visual-card-head">
        <div>
          <h3>{`知识依据 ${index + 1}`}</h3>
          <p className="muted">{item.knowledge_summary || '已返回专科知识依据。'}</p>
        </div>
        <span className="visual-confidence">{`置信度 ${confidenceLabel}`}</span>
      </header>
      <div className="visual-card-grid">
        <div className="visual-card-section">
          <span className="visual-card-label">知识摘要</span>
          <p>{item.knowledge_summary || '暂无结构化知识摘要'}</p>
        </div>
        <div className="visual-card-section">
          <span className="visual-card-label">命中实体</span>
          {entities.length ? (
            <div className="knowledge-chip-list">
              {entities.map((entry, entryIndex) => (
                <span key={`entity-${index}-${entryIndex}`} className="knowledge-chip">
                  {entry.name}{entry.label ? ` · ${entry.label}` : ''}
                </span>
              ))}
            </div>
          ) : (
            <p className="muted">本轮未命中明确实体</p>
          )}
        </div>
        <div className="visual-card-section">
          <span className="visual-card-label">命中关系 / 路径</span>
          {relations.length ? (
            <div className="summary-list compact">
              {relations.map((entry, entryIndex) => (
                <p key={`relation-${index}-${entryIndex}`}>{`${entry.head} - ${entry.relation} - ${entry.tail}`}</p>
              ))}
            </div>
          ) : (
            <p className="muted">本轮未命中明确关系路径</p>
          )}
        </div>
        <div className="visual-card-section">
          <span className="visual-card-label">局限性</span>
          {limitations.length ? (
            <div className="summary-list compact warning">
              {limitations.map((entry, entryIndex) => <p key={`knowledge-limit-${index}-${entryIndex}`}>{entry}</p>)}
            </div>
          ) : (
            <p className="muted">知识检索结果仍需结合问诊和面诊综合判断。</p>
          )}
        </div>
      </div>
    </section>
  )
}

export function SummaryDrawer({ summary, open }) {
  const [previewImage, setPreviewImage] = useState(null)
  const visualObservations = summary.visual_observations || []
  const knowledgeObservations = summary.knowledge_observations || []
  const imageReferences = useMemo(() => (
    summary.image_references?.length
      ? summary.image_references
      : visualObservations
          .filter((item) => item.image_url)
          .map((item, index) => ({
            image_id: item.image_id || `visual-${index}`,
            url: item.image_url,
            file_name: item.image_id ? `图片 ${item.image_id}` : `图片 ${index + 1}`,
          }))
  ), [summary.image_references, visualObservations])
  const imageMap = useMemo(
    () => Object.fromEntries(imageReferences.map((image) => [image.image_id, image])),
    [imageReferences],
  )
  const supplemental = [
    summary.intent_reason,
    summary.clinical_summary,
  ].filter(Boolean)

  if (!open) return null

  return (
    <>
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
            {visualObservations.map((item, index) => (
              <VisualObservationCard
                key={`${item.image_id || 'visual'}-${index}`}
                item={item}
                image={imageMap[item.image_id] || null}
                index={index}
                onPreview={setPreviewImage}
              />
            ))}
            {knowledgeObservations.map((item, index) => (
              <KnowledgeEvidenceCard
                key={`knowledge-${index}-${item.knowledge_summary || item.tool_name || 'item'}`}
                item={item}
                index={index}
              />
            ))}
            <SummaryListCard title="护理建议" items={summary.care_plan || []} />
            <SummaryListCard title="需要警惕的情况" items={summary.warning_signs || []} />
            <SummaryListCard title="补充说明" items={supplemental} />
          </div>
        </div>
      </aside>
      {previewImage ? (
        <div className="image-lightbox" role="dialog" aria-modal="true" onClick={() => setPreviewImage(null)}>
          <div className="image-lightbox-backdrop" />
          <div className="image-lightbox-dialog" onClick={(event) => event.stopPropagation()}>
            <button type="button" className="image-lightbox-close" onClick={() => setPreviewImage(null)}>
              关闭
            </button>
            <img
              src={previewImage.url || previewImage.image_url}
              alt={previewImage.file_name || '图片预览'}
              className="image-lightbox-image"
            />
            <p className="muted image-lightbox-caption">{previewImage.file_name || '图片预览'}</p>
          </div>
        </div>
      ) : null}
    </>
  )
}
