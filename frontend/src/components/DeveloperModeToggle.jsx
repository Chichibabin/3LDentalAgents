export function DeveloperModeToggle({ enabled, onChange }) {
  return (
    <button className={`dev-toggle ${enabled ? 'enabled' : ''}`} onClick={() => onChange(!enabled)} type="button">
      {enabled ? '关闭调试信息' : '显示调试信息'}
    </button>
  )
}
