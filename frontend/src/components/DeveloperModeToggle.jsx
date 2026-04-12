export function DeveloperModeToggle({ enabled, onChange }) {
  return (
    <button className={`dev-toggle ${enabled ? 'enabled' : ''}`} onClick={() => onChange(!enabled)} type="button">
      开发者模式 {enabled ? 'ON' : 'OFF'}
    </button>
  )
}
