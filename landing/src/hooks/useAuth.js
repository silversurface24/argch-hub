import { useCallback } from 'react'

export function useAuth() {
  const logout = useCallback(() => {
    // Simple logout - in a real app this would clear tokens, redirect, etc.
    console.log('Logout called')
    window.location.href = '/'
  }, [])

  return { logout }
}
