import { useEffect, useState } from 'react'

const KEY = 'oral-agent-developer-mode'

export function useDeveloperMode() {
  const [enabled, setEnabled] = useState(() => window.localStorage.getItem(KEY) === 'true')

  useEffect(() => {
    window.localStorage.setItem(KEY, String(enabled))
  }, [enabled])

  return { enabled, setEnabled }
}
