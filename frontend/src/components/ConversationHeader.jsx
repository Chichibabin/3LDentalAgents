import { DeveloperModeToggle } from './DeveloperModeToggle'

export function ConversationHeader({
  developerMode,
  setDeveloperMode,
  title,
  subject,
  onChangeSubject,
  onCreateSubject,
  summaryOpen,
  onToggleSummary,
  onExport,
  exportDisabled,
}) {
  // 限制title最大显示长度，超出省略
    const maxTitleLength = 32;
  const displayTitle = (title || '新对话').length > maxTitleLength
    ? (title || '新对话').slice(0, maxTitleLength) + '...'
    : (title || '新对话');
  const subjectOptions = (subject?.subjects || []).filter((item) => !item.is_temporary || item.subject_id === subject?.subject_id)
  return (
    <header className="conversation-header compact">
      <div style={{ minWidth: 0 }}>
        <p className="eyebrow">在线问诊</p>
        <h1
          style={{
            whiteSpace: 'nowrap',
            overflow: 'hidden',
            textOverflow: 'ellipsis',
            maxWidth: '340px',
            minWidth: 0,
          }}
          title={title || '新对话'}
        >
          {displayTitle}
        </h1>
        <div className="subject-toolbar">
          <span className="subject-label">当前咨询对象</span>
          <select
            className="subject-select"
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
      </div>
      <div className="header-actions">
        <DeveloperModeToggle enabled={developerMode} onChange={setDeveloperMode} />
        <button type="button" className="secondary" onClick={onExport} disabled={exportDisabled}>
          导出完整记录
        </button>
        <button type="button" className="secondary" onClick={onToggleSummary}>
          {summaryOpen ? '收起病情摘要' : '展开病情摘要'}
        </button>
      </div>
    </header>
  )
}
