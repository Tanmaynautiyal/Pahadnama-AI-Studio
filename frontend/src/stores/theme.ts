/** Theme management: light / dark / system, persisted, applied via data-theme. */
import { useCallback, useEffect, useState } from 'react'

export type ThemePreference = 'light' | 'dark' | 'system'
const STORAGE_KEY = 'pn_theme'

function applyPreference(pref: ThemePreference) {
  const root = document.documentElement
  if (pref === 'system') {
    root.removeAttribute('data-theme')
  } else {
    root.setAttribute('data-theme', pref)
  }
}

function initialPreference(): ThemePreference {
  try {
    const stored = localStorage.getItem(STORAGE_KEY)
    if (stored === 'light' || stored === 'dark' || stored === 'system') return stored
  } catch {
    /* storage unavailable — fall through to system */
  }
  return 'system'
}

export function useTheme() {
  const [preference, setPreferenceState] = useState<ThemePreference>(initialPreference)

  useEffect(() => {
    applyPreference(preference)
  }, [preference])

  // "system" tracks OS changes live.
  useEffect(() => {
    if (preference !== 'system') return
    const mq = window.matchMedia('(prefers-color-scheme: dark)')
    const listener = () => applyPreference('system')
    mq.addEventListener('change', listener)
    return () => mq.removeEventListener('change', listener)
  }, [preference])

  const setPreference = useCallback((pref: ThemePreference) => {
    try {
      localStorage.setItem(STORAGE_KEY, pref)
    } catch {
      /* non-fatal */
    }
    setPreferenceState(pref)
  }, [])

  const toggle = useCallback(() => {
    const root = document.documentElement
    const isDark =
      root.getAttribute('data-theme') === 'dark' ||
      (root.getAttribute('data-theme') === null &&
        window.matchMedia('(prefers-color-scheme: dark)').matches)
    setPreference(isDark ? 'light' : 'dark')
  }, [setPreference])

  return { preference, setPreference, toggle }
}
