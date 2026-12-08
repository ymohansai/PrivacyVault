import { UploadCloud, X } from 'lucide-react'
import { useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import Alert from '../components/Alert'
import Button from '../components/Button'
import { useToast } from '../components/Toast'
import { Card, PageHeader, TextInput } from '../components/ui'
import { useApi } from '../hooks/useApi'
import { parseApiError } from '../services/api'
import { documentsApi } from '../services/documents'
import { formatBytes } from '../utils/format'

export default function Upload() {
  const navigate = useNavigate()
  const toast = useToast()
  const input = useRef(null)
  const { data: rules } = useApi(documentsApi.types, [])
  const [file, setFile] = useState(null)
  const [title, setTitle] = useState('')
  const [description, setDescription] = useState('')
  const [progress, setProgress] = useState(0)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [drag, setDrag] = useState(false)

  const choose = (f) => {
    setError('')
    if (!f) return
    if (rules && f.size > rules.max_bytes) { setError(`That file is ${formatBytes(f.size)}. The limit is ${formatBytes(rules.max_bytes)}.`); return }
    setFile(f)
    if (!title) setTitle(f.name.replace(/\.[^.]+$/, ''))
  }

  const submit = async (e) => {
    e.preventDefault()
    if (!file) { setError('Choose a file to upload.'); return }
    setBusy(true); setError(''); setProgress(0)
    try {
      const doc = await documentsApi.upload(file, title.trim(), description.trim(), setProgress)
      toast.success('Document uploaded.')
      navigate(`/app/documents/${doc.id}`)
    } catch (err) {
      setError(parseApiError(err).message)
      setBusy(false)
    }
  }

  return (
    <>
      <PageHeader title="Upload document" subtitle="Files are stored privately and checked with a SHA-256 checksum." back={{ to: '/app/documents', label: 'My documents' }} />
      <form onSubmit={submit} className="max-w-2xl space-y-6">
        {error && <Alert>{error}</Alert>}
        <div onDragOver={(e) => { e.preventDefault(); setDrag(true) }} onDragLeave={() => setDrag(false)}
          onDrop={(e) => { e.preventDefault(); setDrag(false); choose(e.dataTransfer.files?.[0]) }}
          className={`rounded-2xl border-2 border-dashed bg-white p-8 text-center transition-colors ${drag ? 'border-brand bg-brand-50' : 'border-line'}`}>
          {file ? (
            <div className="flex items-center justify-between gap-3 text-left">
              <div className="min-w-0"><p className="truncate font-semibold">{file.name}</p><p className="text-sm text-muted">{formatBytes(file.size)}</p></div>
              <button type="button" onClick={() => { setFile(null); if (input.current) input.current.value = '' }} aria-label="Remove selected file" className="rounded-lg p-2 text-muted hover:bg-paper hover:text-ink"><X size={18} /></button>
            </div>
          ) : (
            <>
              <UploadCloud className="mx-auto text-brand" size={32} aria-hidden="true" />
              <p className="mt-3 font-medium">Drag a file here, or</p>
              <Button type="button" variant="outline" className="mt-3" onClick={() => input.current?.click()}>Choose a file</Button>
              <p className="mt-4 text-xs text-muted">{rules ? `Allowed: ${rules.types.join(', ')}. Up to ${formatBytes(rules.max_bytes)}.` : 'Loading limits…'}</p>
            </>
          )}
          <input ref={input} type="file" className="sr-only" aria-label="Document file" tabIndex={-1} onChange={(e) => choose(e.target.files?.[0])} />
        </div>
        <TextInput label="Title" value={title} onChange={(e) => setTitle(e.target.value)} maxLength={255} placeholder="Defaults to the file name" />
        <label className="block text-sm">
          <span className="mb-1.5 block font-medium">Description <span className="font-normal text-muted">(optional)</span></span>
          <textarea value={description} onChange={(e) => setDescription(e.target.value)} maxLength={2000} rows={3} className="block w-full rounded-lg border border-line bg-white px-3 py-2.5 text-sm shadow-sm focus:border-brand" />
        </label>
        {busy && <div role="progressbar" aria-valuenow={progress} aria-valuemin={0} aria-valuemax={100} aria-label="Upload progress" className="h-2 overflow-hidden rounded-full bg-line"><div className="h-full bg-brand transition-all" style={{ width: `${progress}%` }} /></div>}
        <Button type="submit" disabled={busy || !file}>{busy ? `Uploading… ${progress}%` : 'Upload document'}</Button>
      </form>
    </>
  )
}
