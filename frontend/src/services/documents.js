import api from './api'

const unwrap = (res) => res.data.data
const MULTIPART = { 'Content-Type': 'multipart/form-data' } // overrides the JSON default so axios keeps FormData
const form = (obj) => { const f = new FormData(); Object.entries(obj).forEach(([k, v]) => v != null && v !== '' && f.append(k, v)); return f }

export const documentsApi = {
  list: (params) => api.get('/documents', { params }).then(unwrap),
  deleted: (params) => api.get('/documents/trash', { params }).then(unwrap),
  restoreDeleted: (id) => api.post(`/documents/${id}/restore`).then(unwrap),
  shared: (params) => api.get('/shared', { params }).then(unwrap),
  summary: () => api.get('/documents/summary').then(unwrap),
  types: () => api.get('/documents/types').then(unwrap),
  get: (id) => api.get(`/documents/${id}`).then(unwrap),
  upload: (file, title, description, onProgress) =>
    api.post('/documents/upload', form({ file, title, description }), {
      headers: MULTIPART,
      onUploadProgress: (e) => onProgress?.(e.total ? Math.round((e.loaded / e.total) * 100) : 0),
    }).then(unwrap),
  replace: (id, file) => api.put(`/documents/${id}`, form({ file }), { headers: MULTIPART }).then(unwrap),
  updateMetadata: (id, body) => api.patch(`/documents/${id}/metadata`, body).then(unwrap),
  remove: (id, password) => api.delete(`/documents/${id}`, { data: { password } }).then(unwrap),
  integrity: (id) => api.get(`/documents/${id}/integrity`).then(unwrap),
  view: (id) => api.get(`/documents/${id}/view`, { responseType: 'blob' }),
  download: (id) => api.get(`/documents/${id}/download`, { responseType: 'blob' }),

  versions: (id) => api.get(`/documents/${id}/versions`).then(unwrap),
  verifyVersion: (id, versionId) => api.get(`/documents/${id}/versions/${versionId}`).then(unwrap),
  restore: (id, versionId) => api.post(`/documents/${id}/versions/${versionId}/restore`).then(unwrap),

  share: (id, email, permission) => api.post(`/documents/${id}/share`, { email, permission }).then(unwrap),
  permissions: (id) => api.get(`/documents/${id}/permissions`).then(unwrap),
  updatePermission: (id, recipientId, permission) =>
    api.patch(`/documents/${id}/permissions/${recipientId}`, { permission }).then(unwrap),
  revoke: (id, recipientId) => api.delete(`/documents/${id}/permissions/${recipientId}`).then(unwrap),

  audit: (id, params) => api.get(`/audit/documents/${id}`, { params }).then(unwrap),
  myActivity: (params) => api.get('/audit/me', { params }).then(unwrap),
}

export const adminApi = {
  dashboard: () => api.get('/admin/dashboard').then(unwrap),
  users: (params) => api.get('/admin/users', { params }).then(unwrap),
  user: (id) => api.get(`/admin/users/${id}`).then(unwrap),
  userActivity: (id, params) => api.get(`/admin/users/${id}/activity`, { params }).then(unwrap),
  updateUser: (id, body) => api.patch(`/admin/users/${id}`, body).then(unwrap),
  documents: (params) => api.get('/admin/documents', { params }).then(unwrap),
  auditLogs: (params) => api.get('/admin/audit-logs', { params }).then(unwrap),
  documentAudit: (id, params) => api.get(`/admin/documents/${id}/audit`, { params }).then(unwrap),
  securityEvents: (params) => api.get('/admin/security-events', { params }).then(unwrap),
  integrityFailures: (params) => api.get('/admin/integrity-failures', { params }).then(unwrap),
  verifyAudit: () => api.get('/audit/verify').then(unwrap),
}

/** Blob errors arrive as Blobs; turn them back into the JSON error the API sent. */
export async function blobError(error) {
  const blob = error?.response?.data
  if (blob instanceof Blob) {
    try { error.response.data = JSON.parse(await blob.text()) } catch { /* not JSON */ }
  }
  return error
}

export function saveBlob(blob, filename) {
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  document.body.appendChild(a)
  a.click()
  a.remove()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}
