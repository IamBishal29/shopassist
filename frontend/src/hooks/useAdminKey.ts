import { useCallback, useState } from 'react'

const STORAGE_KEY = 'shopassist.adminKey'

/**
 * The admin key lives in sessionStorage only: gone when the tab closes, not shared with
 * other tabs, never sent automatically (unlike a cookie). Still readable by any script on
 * the page, so the real defence is keeping XSS out (no raw HTML rendering).
 */
export function useAdminKey() {
  const [adminKey, setAdminKey] = useState<string | null>(() => sessionStorage.getItem(STORAGE_KEY))

  const save = useCallback((key: string) => {
    sessionStorage.setItem(STORAGE_KEY, key)
    setAdminKey(key)
  }, [])

  const clear = useCallback(() => {
    sessionStorage.removeItem(STORAGE_KEY)
    setAdminKey(null)
  }, [])

  return { adminKey, save, clear }
}
