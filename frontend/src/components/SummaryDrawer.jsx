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

function SummaryTextCard({ title, content, tone = 'default' }) {
  if (!content) return null
  return (
    <section className={`summary-card compact ${tone}`}>
      <header className="summary-card-head">
        <h3>{title}</h3>
      </header>
      <p className="summary-card-text">{content}</p>
    </section>
  )
}

function SummaryListCard({ title, items, tone = 'default' }) {
  const visibleItems = (items || []).filter(Boolean).slice(0, 3)
  if (!visibleItems.length) return null
  return (
    <section className={`summary-card compact ${tone}`}>
      <header className="summary-card-head">
        <h3>{title}</h3>
      </header>
      <div className={`summary-list ${tone === 'warning' ? 'warning' : ''}`}>
        {visibleItems.map((item, index) => (
          <p key={`${title}-${index}`}>{item}</p>
        ))}
      </div>
    </section>
  )
}

function ObservationMeta({ label, value }) {
  if (!value) return null
  return (
    <div className="observation-meta">
      <span>{label}</span>
      <p>{value}</p>
    </div>
  )
}

function VisualObservationCard({ item, image, index, onPreview }) {
  if (!item) return null
  const visibleSigns = (item.visible_signs?.length ? item.visible_signs : item.findings || []).slice(0, 2)
  const limitation = (item.limitations || [])[0] || '图片观察只能作为辅助参考，仍需结合医生检查判断。'

  return (
    <section className="summary-card observation-card">
      {image ? (
        <figure className="visual-card-preview compact">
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
      <header className="summary-card-head">
        <h3>{`图片观察 ${index + 1}`}</h3>
      </header>
      <ObservationMeta label="图像结论" value={item.image_conclusion || item.visual_summary || '已完成图像观察'} />
      <SummaryListCard title="可见征象" items={visibleSigns} />
      <ObservationMeta label="说明" value={limitation} />
    </section>
  )
}

function formatKnowledgeHints(item) {
  const entityNames = (item.resolved_entities || []).map((entry) => entry.name).filter(Boolean)
  const relationHints = (item.resolved_relations || []).map((entry) => `${entry.head}—${entry.relation}—${entry.tail}`)
  return [...entityNames, ...relationHints].slice(0, 3)
}

function KnowledgeEvidenceCard({ item, index }) {
  if (!item) return null
  const hints = formatKnowledgeHints(item)
  const limitation = (item.limitations || [])[0] || '图谱检索结果仅作为辅助依据，仍需结合实际检查判断。'

  return (
    <section className="summary-card observation-card knowledge-card">
      <header className="summary-card-head">
        <h3>{`知识依据 ${index + 1}`}</h3>
      </header>
      <ObservationMeta label="检索摘要" value={item.knowledge_summary || '已返回专科知识依据。'} />
      <SummaryListCard title="参考信息" items={hints} />
      <ObservationMeta label="说明" value={limitation} />
    </section>
  )
}

function SubjectManagerCard({ subject, onChangeSubject, onCreateSubject }) {
  const subjectOptions = (subject?.subjects || []).filter((item) => !item.is_temporary || item.subject_id === subject?.subject_id)
  return (
    <section className="summary-card compact subject-manager-card">
      <header className="summary-card-head">
        <h3>当前咨询对象</h3>
      </header>
      <div className="subject-manager-body">
        <select
          className="subject-select summary-subject-select"
          value={subject?.subject_id || ''}
          onChange={(event) => onChangeSubject(event.target.value)}
        >
          {subjectOptions.map((item) => (
            <option key={item.subject_id} value={item.subject_id}>
              {item.label}{item.summary ? `｜${item.summary.slice(0, 12)}` : ''}
            </option>
          ))}
        </select>
        <button type="button" className="secondary subject-create" onClick={onCreateSubject}>
          新建对象
        </button>
      </div>
    </section>
  )
}

export function SummaryDrawer({ summary, open, subject, onChangeSubject, onCreateSubject }) {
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

  if (!open) return null

  return (
    <>
      <aside className="summary-drawer open">
        <div className="summary-content summary-panel">
          <div className="summary-top">
            <p className="eyebrow">病情摘要</p>
            <h2 className="summary-title">当前整理结果</h2>
            <div className="summary-chip-grid">
              <SummaryChip label="咨询对象" value={summary.subject_label || '临时咨询对象'} tone="blue" />
              <SummaryChip label="问诊类型" value={displayIntent(summary.intent)} tone="blue" />
              <SummaryChip label="当前状态" value={displayDecision(summary.decision)} tone="slate" />
              <SummaryChip label="风险等级" value={displayRisk(summary.risk_level)} tone="amber" />
            </div>
          </div>
          <div className="summary-scroll">
            <SubjectManagerCard
              subject={subject}
              onChangeSubject={onChangeSubject}
              onCreateSubject={onCreateSubject}
            />
            <SummaryTextCard title="当前判断" content={summary.clinical_summary} />
            <SummaryTextCard title="该对象长期记录" content={summary.long_term_memory?.summary} tone="default" />
            <SummaryListCard title="还需要补充" items={summary.missing_evidence} />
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
            <SummaryListCard title="当前建议" items={summary.care_plan} />
            <SummaryListCard title="需要尽快就医的情况" items={summary.warning_signs} tone="warning" />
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
