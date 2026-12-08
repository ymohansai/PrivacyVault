import { useEffect, useState } from 'react'
import Alert from './Alert'
import Button from './Button'
import Modal from './Modal'
import { Select, TextInput } from './ui'
import { parseApiError } from '../services/api'
import { documentsApi } from '../services/documents'
import { formatBytes } from '../utils/format'

function useSubmit(action, onDone) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState({ message: '', fields: {} })
  const run = async () => {
    setBusy(true); setError({ message: '', fields: {} })
    try { await action(); onDone() } catch (err) { setError(parseApiError(err)) } finally { setBusy(false) }
  }
  return { busy, error, run, clear: () => setError({ message: '', fields: {} }) }
}

export function ShareDialog({ open, onClose, docId, onDone }) {
  const [email, setEmail] = useState('')
  const [permission, setPermission] = useState('VIEW')
  const s = useSubmit(() => documentsApi.share(docId, email.trim(), permission), () => { setEmail(''); onDone(`Shared with ${email.trim()}.`) })
  useEffect(() => { if (open) { setEmail(''); setPermission('VIEW'); s.clear() } }, [open]) // eslint-disable-line react-hooks/exhaustive-deps
  return (
    <Modal open={open} onClose={onClose} title="Share document"
      footer={<><Button variant="outline" onClick={onClose}>Cancel</Button><Button onClick={s.run} disabled={s.busy || !email.trim()}>{s.busy ? 'Sharing…' : 'Share'}</Button></>}>
      <form onSubmit={(e) => { e.preventDefault(); if (email.trim()) s.run() }} className="space-y-4">
        {s.error.message && <Alert>{s.error.fields.email?.[0] || s.error.message}</Alert>}
        <TextInput label="Recipient's email" type="email" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="name@example.com" data-autofocus autoComplete="off" />
        <fieldset>
          <legend className="mb-2 text-sm font-medium">Permission</legend>
          {[['VIEW', 'View only', 'Preview in the browser. No download.'], ['DOWNLOAD', 'Can download', 'Preview and download the current version.']].map(([v, label, hint]) => (
            <label key={v} className={`mb-2 flex cursor-pointer items-start gap-3 rounded-xl border p-3 ${permission === v ? 'border-brand bg-brand-50' : 'border-line'}`}>
              <input type="radio" name="permission" value={v} checked={permission === v} onChange={() => setPermission(v)} className="mt-1" />
              <span><span className="block text-sm font-semibold">{label}</span><span className="text-sm text-muted">{hint}</span></span>
            </label>
          ))}
          <p className="text-xs text-muted">Recipients can never edit, replace, rename or delete your original.</p>
        </fieldset>
        <button type="submit" className="sr-only">Share</button>
      </form>
    </Modal>
  )
}

export function EditDialog({ open, onClose, doc, onDone }) {
  const [title, setTitle] = useState('')
  const [description, setDescription] = useState('')
  const s = useSubmit(() => documentsApi.updateMetadata(doc.id, { title: title.trim(), description: description.trim() }), () => onDone('Details updated.'))
  useEffect(() => { if (open) { setTitle(doc.title); setDescription(doc.description || ''); s.clear() } }, [open]) // eslint-disable-line react-hooks/exhaustive-deps
  return (
    <Modal open={open} onClose={onClose} title="Edit details"
      footer={<><Button variant="outline" onClick={onClose}>Cancel</Button><Button onClick={s.run} disabled={s.busy || !title.trim()}>{s.busy ? 'Saving…' : 'Save'}</Button></>}>
      <div className="space-y-4">
        {s.error.message && <Alert>{s.error.fields.title?.[0] || s.error.fields.description?.[0] || s.error.message}</Alert>}
        <TextInput label="Title" value={title} onChange={(e) => setTitle(e.target.value)} maxLength={255} data-autofocus />
        <label className="block text-sm"><span className="mb-1.5 block font-medium">Description</span>
          <textarea value={description} onChange={(e) => setDescription(e.target.value)} rows={4} maxLength={2000} className="block w-full rounded-lg border border-line bg-white px-3 py-2.5 text-sm shadow-sm focus:border-brand" /></label>
      </div>
    </Modal>
  )
}

export function ReplaceDialog({ open, onClose, docId, onDone }) {
  const [file, setFile] = useState(null)
  const s = useSubmit(() => documentsApi.replace(docId, file), () => onDone('New version uploaded.'))
  useEffect(() => { if (open) { setFile(null); s.clear() } }, [open]) // eslint-disable-line react-hooks/exhaustive-deps
  return (
    <Modal open={open} onClose={onClose} title="Replace document"
      footer={<><Button variant="outline" onClick={onClose}>Cancel</Button><Button onClick={s.run} disabled={s.busy || !file}>{s.busy ? 'Uploading…' : 'Upload new version'}</Button></>}>
      <div className="space-y-4 text-sm">
        {s.error.message && <Alert>{s.error.message}</Alert>}
        <p className="text-muted">This adds a <strong className="text-ink">new version</strong>. The current file is kept in the version history and can be restored. People you shared with will see the new version.</p>
        <input type="file" data-autofocus aria-label="New file" onChange={(e) => setFile(e.target.files?.[0] || null)} className="block w-full rounded-lg border border-line bg-white p-2.5 text-sm file:mr-3 file:rounded-md file:border-0 file:bg-brand-50 file:px-3 file:py-1.5 file:font-semibold file:text-brand-700" />
        {file && <p className="text-muted">{file.name} ({formatBytes(file.size)})</p>}
      </div>
    </Modal>
  )
}

export function DeleteDocumentDialog({ open, onClose, doc, onDone }) {
  const [password, setPassword] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)

  useEffect(() => {
    if (open) { setPassword(''); setError(null) }
  }, [open])

  const submit = async (event) => {
    event.preventDefault()
    if (!password || busy) return
    setBusy(true)
    setError(null)
    try {
      await documentsApi.remove(doc.id, password)
      setPassword('')
      onDone()
    } catch (err) {
      setError(parseApiError(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <Modal open={open} onClose={busy ? () => {} : onClose} title="Move document to trash"
      footer={<><Button variant="outline" onClick={onClose} disabled={busy}>Cancel</Button><Button type="submit" form="delete-document-form" variant="danger" disabled={busy || !password}>{busy ? 'Moving…' : 'Move to trash'}</Button></>}>
      <form id="delete-document-form" onSubmit={submit} className="space-y-4">
        <p className="text-sm leading-relaxed text-muted">
          “{doc.title}” will be hidden from people you shared it with. You can restore it from My documents for 7 days; after that, its file contents are permanently deleted.
        </p>
        {error && <Alert>{error.code === 'INCORRECT_PASSWORD' ? 'The password is incorrect.' : error.message}</Alert>}
        <TextInput label="Confirm your password" type="password" value={password}
          onChange={(event) => setPassword(event.target.value)} autoComplete="current-password" data-autofocus />
      </form>
    </Modal>
  )
}

export { Select }
