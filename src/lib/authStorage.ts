/**
 * Auth credentials per browser tab (sessionStorage).
 * localStorage is shared across all tabs on the same origin, so a second login
 * overwrote the first user's token and caused mixed task data across tabs.
 */
const TOKEN_KEY = 'token'
const USER_KEY = 'user'

const storage = () => sessionStorage

function migrateLegacyLocalStorage(): void {
  try {
    const legacyToken = localStorage.getItem(TOKEN_KEY)
    if (!legacyToken || storage().getItem(TOKEN_KEY)) return
    storage().setItem(TOKEN_KEY, legacyToken)
    const legacyUser = localStorage.getItem(USER_KEY)
    if (legacyUser) storage().setItem(USER_KEY, legacyUser)
    localStorage.removeItem(TOKEN_KEY)
    localStorage.removeItem(USER_KEY)
  } catch {
    /* storage unavailable */
  }
}

migrateLegacyLocalStorage()

export function getAuthToken(): string {
  try {
    return storage().getItem(TOKEN_KEY) || ''
  } catch {
    return ''
  }
}

export function getAuthUserJson(): string | null {
  try {
    return storage().getItem(USER_KEY)
  } catch {
    return null
  }
}

export function setAuthSession(token: string, userJson: string): void {
  try {
    storage().setItem(TOKEN_KEY, token)
    storage().setItem(USER_KEY, userJson)
  } catch {
    /* ignore */
  }
}

export function clearAuthSession(): void {
  try {
    storage().removeItem(TOKEN_KEY)
    storage().removeItem(USER_KEY)
  } catch {
    /* ignore */
  }
}
