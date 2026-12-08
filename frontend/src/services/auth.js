import api, { clearCsrfToken, setCsrfToken } from './api'

const unwrap = (response) => response.data.data
const multipart = { 'Content-Type': 'multipart/form-data' }

export const authService = {
  async me() {
    const { data } = await api.get('/auth/me')
    return data.data // { user, session_expires_at }
  },
  profile: () => api.get('/auth/profile').then(unwrap),
  updateProfile: (payload) => api.patch('/auth/profile', payload).then(unwrap),
  changePassword: (payload) => api.post('/auth/change-password', payload).then(unwrap),
  profilePicture: () => api.get('/auth/profile/picture', { responseType: 'blob' }).then((response) => response.data),
  uploadProfilePicture(file) {
    const form = new FormData()
    form.append('file', file)
    return api.put('/auth/profile/picture', form, { headers: multipart }).then(unwrap)
  },
  async register(payload) {
    const { data } = await api.post('/auth/register', payload)
    return data.data.user
  },
  async login(email, password) {
    const { data } = await api.post('/auth/login', { email, password })
    setCsrfToken(data.data.csrf_token) // the session was rotated; use its new token
    return data.data.user
  },
  async logout() {
    try {
      await api.post('/auth/logout', {})
    } finally {
      clearCsrfToken()
    }
  },
}
