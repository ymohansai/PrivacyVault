import { Download, Lock } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useParams } from 'react-router-dom'
import Button from '../components/Button'
import PdfPreview from '../components/PdfPreview'
import { useToast } from '../components/Toast'
import { ErrorState, PageHeader, Spinner } from '../components/ui'
import { parseApiError } from '../services/api'
import { blobError, documentsApi, saveBlob } from '../services/documents'

/** Fetches the file through the authenticated API (never a public URL) and shows it from a temporary blob URL. */
export default function DocumentPreview() {
  const { id } = useParams()
  const toast = useToast()
  const [doc, setDoc] = useState(null)
  const [state, setState] = useState({ loading: true, error: null, url: null, file: null, text: null, kind: null })

  useEffect(() => {
    let revoked = false, objectUrl = null
    ;(async () => {
      try {
        const d = await documentsApi.get(id)
        if (revoked) return
        setDoc(d)
        const res = await documentsApi.view(id)
        if (revoked) return
        const type = res.data.type || ''
        if (type.startsWith('text/')) {
          setState({ loading: false, error: null, url: null, file: null, kind: 'text', text: await res.data.text() })
        } else if (d.role === 'VIEW' && type.startsWith('application/pdf')) {
          setState({ loading: false, error: null, url: null, file: res.data, kind: 'pdf', text: null })
        } else {
          objectUrl = URL.createObjectURL(res.data)
          setState({ loading: false, error: null, url: objectUrl, file: null, kind: type.startsWith('image/') ? 'image' : 'pdf', text: null })
        }
      } catch (err) {
        if (!revoked) setState({ loading: false, error: parseApiError(await blobError(err)), url: null, file: null, text: null, kind: null })
      }
    })()
    return () => { revoked = true; if (objectUrl) URL.revokeObjectURL(objectUrl) }
  }, [id])

  const download = async () => {
    try { const res = await documentsApi.download(id); saveBlob(res.data, doc.current_version.filename) } catch (err) { toast.error(parseApiError(await blobError(err)).message) }
  }
  const canDownload = doc && (doc.role === 'OWNER' || doc.role === 'DOWNLOAD')
  const { loading, error, url, file, text, kind } = state

  return (
    <>
      <PageHeader back={{ to: `/app/documents/${id}`, label: 'Document details' }} title={doc?.title || 'Preview'}
        subtitle={doc && doc.role !== 'OWNER' ? 'Read-only preview.' : undefined}
        actions={canDownload && <Button variant="outline" onClick={download}><Download size={16} aria-hidden="true" />Download</Button>} />
      {loading ? <Spinner label="Verifying and loading the file…" /> : error ? (
        <ErrorState error={error.code === 'PREVIEW_NOT_AVAILABLE' ? { message: canDownload ? 'This file type can’t be previewed in the browser. Use Download instead.' : 'This file type can’t be previewed in the browser, and your permission does not include downloads.' }
          : error.code === 'FORBIDDEN' ? { message: 'You no longer have access to this document.' } : error} />
      ) : (
        <div className="overflow-hidden rounded-2xl border border-line bg-white">
          {kind === 'pdf' && (file ? <PdfPreview file={file} /> : <iframe title="Document preview" src={url} className="h-[75vh] w-full" />)}
          {kind === 'image' && <div className="grid place-items-center bg-paper p-4"><img src={url} alt={doc?.title || 'Document preview'} className="max-h-[75vh] max-w-full object-contain" /></div>}
          {kind === 'text' && <pre className="max-h-[75vh] overflow-auto whitespace-pre-wrap break-words p-6 font-mono text-sm">{text}</pre>}
          {doc?.role === 'VIEW' && <p className="flex items-center gap-2 border-t border-line bg-paper px-5 py-3 text-xs text-muted"><Lock size={14} aria-hidden="true" />View-only: downloading is disabled. This can’t prevent screenshots.</p>}
        </div>
      )}
    </>
  )
}
