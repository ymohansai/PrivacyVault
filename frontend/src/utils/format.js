export function formatDateTime(iso) {
  if (!iso) return ''
  return new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'short' }).format(new Date(iso))
}

export function formatDate(iso) {
  if (!iso) return ''
  return new Intl.DateTimeFormat(undefined, { dateStyle: 'medium' }).format(new Date(iso))
}

export function timeRemaining(iso, now = Date.now()) {
  const ms = new Date(iso).getTime() - now
  if (Number.isNaN(ms) || ms <= 0) return 'expired'
  const h = Math.floor(ms / 3_600_000)
  const m = Math.floor((ms % 3_600_000) / 60_000)
  return h > 0 ? `${h} h ${m} min` : `${m} min`
}

export function formatBytes(n) {
  if (n == null) return ''
  if (n < 1024) return `${n} B`
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} KB`
  return `${(n / (1024 * 1024)).toFixed(1)} MB`
}

export const shortHash = (h) => (h ? `${h.slice(0, 8)}…${h.slice(-6)}` : '')

export const ACTION_LABELS = {
  LOGIN: 'Signed in', LOGOUT: 'Signed out',
  DOCUMENT_UPLOAD: 'Uploaded', DOCUMENT_VIEW: 'Viewed', DOCUMENT_DOWNLOAD: 'Downloaded',
  DOCUMENT_SHARE: 'Shared', DOCUMENT_PERMISSION_UPDATE: 'Permission changed', DOCUMENT_ACCESS_REVOKE: 'Access revoked',
  DOCUMENT_REPLACE: 'Replaced file', DOCUMENT_METADATA_UPDATE: 'Details edited', DOCUMENT_VERSION_RESTORE: 'Version restored',
  DOCUMENT_DELETE: 'Moved to trash', DOCUMENT_RESTORE: 'Restored from trash', DOCUMENT_PURGE: 'Permanently deleted',
  DOCUMENT_DELETE_PASSWORD_FAILURE: 'Failed delete confirmation', DOCUMENT_INTEGRITY_FAILURE: 'Integrity failure',
  UNAUTHORIZED_DOCUMENT_MODIFICATION: 'Blocked: modification attempt', UNAUTHORIZED_DOCUMENT_DELETION: 'Blocked: deletion attempt',
  UNAUTHORIZED_DOCUMENT_ACCESS: 'Blocked: access attempt', UNAUTHORIZED_PERMISSION_CHANGE: 'Blocked: permission change',
  ADMIN_USER_DEACTIVATED: 'Deactivated user', ADMIN_USER_REACTIVATED: 'Reactivated user',
  SESSION_EXPIRED_ACCESS_ATTEMPT: 'Expired-session request',
  PROFILE_UPDATE: 'Updated profile', PASSWORD_CHANGE: 'Changed password', PASSWORD_CHANGE_FAILURE: 'Failed password change',
}
export const actionLabel = (a, metadata) => {
  if (a === 'ADMIN_USER_UPDATE') {
    if (metadata?.account_status === 'Deactivated') return ACTION_LABELS.ADMIN_USER_DEACTIVATED
    if (metadata?.account_status === 'Reactivated') return ACTION_LABELS.ADMIN_USER_REACTIVATED
    return 'Account updated'
  }
  return ACTION_LABELS[a] || a
}

const HIDDEN_MY_ACTIVITY_ACTIONS = new Set([
  'SESSION_EXPIRED_ACCESS_ATTEMPT', 'PROFILE_UPDATE', 'PASSWORD_CHANGE', 'PASSWORD_CHANGE_FAILURE',
])
export const MY_ACTIVITY_ACTIONS = Object.keys(ACTION_LABELS).filter((action) => !HIDDEN_MY_ACTIVITY_ACTIONS.has(action))

export const CHANGE_LABELS = { UPLOAD: 'Uploaded', REPLACE: 'Replaced', RESTORE: 'Restored' }
export const PERMISSION_LABELS = { OWNER: 'Owner', DOWNLOAD: 'Can download', VIEW: 'View only' }

export function calculateAge(dateOfBirth) {
  if (!dateOfBirth) return null
  const [year, month, day] = dateOfBirth.split('-').map(Number)
  const today = new Date()
  let age = today.getFullYear() - year
  if (today.getMonth() + 1 < month || (today.getMonth() + 1 === month && today.getDate() < day)) age--
  return age >= 0 ? age : null
}
