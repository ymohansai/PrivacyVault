import axios from 'axios'

const baseURL = import.meta.env.VITE_API_URL || '/api/v1'

// Cookies carry the session. Nothing authentication-related is ever put in localStorage/sessionStorage.
const api = axios.create({ baseURL, withCredentials: true, headers: { 'Content-Type': 'application/json' } })

// The CSRF token is held in memory only and re-fetched whenever the session changes.
let csrfToken = null
let pending = null

export function setCsrfToken(token) { csrfToken = token }
export function clearCsrfToken() { csrfToken = null }

export async function ensureCsrf() {
  if (csrfToken) return csrfToken
  if (!pending) {
    pending = axios
      .get(`${baseURL}/auth/csrf`, { withCredentials: true })
      .then((res) => (csrfToken = res.data.data.csrf_token))
      .finally(() => { pending = null })
  }
  return pending
}

const SAFE = ['get', 'head', 'options']

api.interceptors.request.use(async (config) => {
  if (!SAFE.includes((config.method || 'get').toLowerCase())) {
    config.headers['X-CSRFToken'] = await ensureCsrf()
  }
  return config
})

api.interceptors.response.use(
  (res) => res,
  async (error) => {
    const { config, response } = error
    const code = response?.data?.error?.code
    // A stale token (e.g. session rotated in another tab): fetch a new one and retry once.
    if (response?.status === 403 && code === 'CSRF_FAILED' && config && !config._retried) {
      config._retried = true
      clearCsrfToken()
      return api(config)
    }
    // Session ended on the server: tell the app so it can return to the sign-in page.
    if (response?.status === 401 && (code === 'SESSION_EXPIRED' || code === 'AUTHENTICATION_REQUIRED')
        && !config?.url?.includes('/auth/')) {
      window.dispatchEvent(new CustomEvent('tv:unauthorized', { detail: { code } }))
    }
    return Promise.reject(error)
  },
)

/** Pull a human-readable message and per-field errors out of an API error. */
export function parseApiError(error, fallback = 'Something went wrong. Try again.') {
  const e = error?.response?.data?.error
  if (!e) {
    return { message: error?.response ? fallback : 'Cannot reach the server. Check your connection.', fields: {}, code: null }
  }
  const fields = {}
  if (e.details && typeof e.details === 'object') {
    for (const [k, v] of Object.entries(e.details)) fields[k] = Array.isArray(v) ? v : [String(v)]
  }
  return { message: e.message || fallback, fields, code: e.code }
}

export default api
