import { Download, Edit3, Eye, FileClock, History, Pencil, RefreshCw, ScrollText, Share2, Trash2, UploadCloud, UserX, Info } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import Button from '../components/Button'
import { DeleteDocumentDialog, EditDialog, ReplaceDialog, ShareDialog } from '../components/DocumentDialogs'
import { ConfirmDialog } from '../components/Modal'
import { useToast } from '../components/Toast'
import { Badge, Card, ErrorState, FileIcon, IntegrityBadge, PageHeader, PermissionBadge, Spinner } from '../components/ui'
import { useApi } from '../hooks/useApi'
import { parseApiError } from '../services/api'
import { blobError, documentsApi, saveBlob } from '../services/documents'
import { formatBytes, formatDateTime, PERMISSION_LABELS } from '../utils/format'

function Fact({ label, children }) {
  return <div><dt className="text-xs font-medium uppercase tracking-wide text-muted">{label}</dt><dd className="mt-1 break-words text-sm font-medium">{children}</dd></div>
}

export default function DocumentDetails() {
  const { id } = useParams()
  const navigate = useNavigate()
  const toast = useToast()
  const { data: doc, loading, error, reload } = useApi(() => documentsApi.get(id), [id])
  const [integrity, setIntegrity] = useState('checking')
  const [dialog, setDialog] = useState(null)
  const [busy, setBusy] = useState(false)
  const [target, setTarget] = useState(null)

  const verify = async () => {
    setIntegrity('checking')
    try { await documentsApi.integrity(id); setIntegrity('verified') } catch (err) { setIntegrity(parseApiError(err).code === 'INTEGRITY_FAILURE' ? 'failed' : 'unknown') }
  }
  useEffect(() => { if (doc) verify() }, [doc?.current_version?.id]) // eslint-disable-line react-hooks/exhaustive-deps

  if (loading && !doc) return <Spinner />
  if (error) return <ErrorState error={error.code === 'FORBIDDEN' ? { message: 'You do not have access to this document.' } : error} onRetry={reload} />

  const owner = doc.role === 'OWNER'
  const v = doc.current_version
  const done = (msg) => { setDialog(null); toast.success(msg); reload() }
  const download = async () => {
    setBusy(true)
    try { const res = await documentsApi.download(id); saveBlob(res.data, v.filename) } catch (err) { toast.error(parseApiError(await blobError(err)).message) } finally { setBusy(false) }
  }
  const run = async (fn, msg) => {
    setBusy(true)
    try { await fn(); toast.success(msg); setDialog(null); return true } catch (err) { toast.error(parseApiError(err).message); return false } finally { setBusy(false) }
  }
  const canDownload = owner || doc.role === 'DOWNLOAD'

  return (
    <>
      <PageHeader back={owner ? { to: '/app/documents', label: 'My documents' } : { to: '/app/shared', label: 'Shared with me' }}
        title={doc.title} subtitle={doc.description || undefined}
        actions={<>
          <Button to={`/app/documents/${id}/preview`} variant="outline"><Eye size={16} aria-hidden="true" />Preview</Button>
          {canDownload && <Button onClick={download} disabled={busy}><Download size={16} aria-hidden="true" />Download</Button>}
        </>} />

      <div className="grid gap-6 lg:grid-cols-[1.5fr_1fr]">
        <div className="space-y-6">
          <Card>
            <div className="flex items-start gap-4">
              <FileIcon className="h-14 w-14" />
              <div className="min-w-0 flex-1">
                <p className="truncate font-display text-lg font-semibold">{v.filename}</p>
                <div className="mt-2 flex flex-wrap gap-2"><PermissionBadge role={doc.role} /><Badge>Version {v.version_number}</Badge><IntegrityBadge status={integrity === 'checking' ? 'checking' : integrity} /></div>
              </div>
              <button type="button" onClick={verify} aria-label="Verify integrity again" title="Verify integrity again" className="rounded-lg p-2 text-muted hover:bg-paper hover:text-brand"><RefreshCw size={18} className={integrity === 'checking' ? 'animate-spin' : ''} /></button>
            </div>
            {integrity === 'failed' && <p role="alert" className="mt-4 rounded-lg bg-rose-50 p-3 text-sm text-rose">This file failed its integrity check and will not be served. The event has been recorded in the audit trail.</p>}
            <dl className="mt-6 grid gap-5 border-t border-line pt-6 sm:grid-cols-2">
              <Fact label="Owner">{doc.owner.full_name}<span className="block font-normal text-muted">{doc.owner.email}</span></Fact>
              <Fact label="File type">{v.extension.toUpperCase()} <span className="font-normal text-muted">({v.mime_type.split(';')[0]})</span></Fact>
              <Fact label="Size">{formatBytes(v.size)}</Fact>
              <Fact label="Uploaded">{formatDateTime(doc.created_at)}</Fact>
              <Fact label="Last updated">{formatDateTime(doc.updated_at)}</Fact>
              <Fact label="Current version">Version {v.version_number}{owner && doc.version_count ? ` of ${doc.version_count}` : ''}</Fact>
              {owner && <div className="sm:col-span-2"><Fact label="SHA-256 checksum"><span className="break-all font-mono text-xs">{v.sha256}</span></Fact></div>}
            </dl>
          </Card>

          {owner ? (
            <Card title="People with access" icon={Share2} action={<Button variant="outline" onClick={() => setDialog('share')}><Share2 size={16} aria-hidden="true" />Share</Button>}>
              {doc.permissions.length === 0 ? <p className="text-sm text-muted">Only you can see this document. Share it with a registered user by email.</p> : (
                <ul className="divide-y divide-line">
                  {doc.permissions.map((p) => (
                    <li key={p.recipient.id} className="flex flex-wrap items-center gap-3 py-3">
                      <div className="min-w-0 flex-1"><p className="truncate text-sm font-semibold">{p.recipient.full_name}</p><p className="truncate text-xs text-muted">{p.recipient.email}</p></div>
                      <label className="sr-only" htmlFor={`perm-${p.recipient.id}`}>Permission for {p.recipient.full_name}</label>
                      <select id={`perm-${p.recipient.id}`} value={p.permission} disabled={busy}
                        onChange={async (e) => { if (await run(() => documentsApi.updatePermission(id, p.recipient.id, e.target.value), 'Permission updated.')) reload() }}
                        className="rounded-lg border border-line bg-white px-2.5 py-2 text-sm">
                        <option value="VIEW">{PERMISSION_LABELS.VIEW}</option><option value="DOWNLOAD">{PERMISSION_LABELS.DOWNLOAD}</option>
                      </select>
                      <button type="button" onClick={() => setTarget(p.recipient)} className="inline-flex items-center gap-1.5 rounded-lg border border-line px-3 py-2 text-sm font-semibold hover:border-rose hover:bg-rose-50 hover:text-rose"><UserX size={15} aria-hidden="true" />Revoke</button>
                    </li>
                  ))}
                </ul>
              )}
            </Card>
          ) : (
            <Card title="Your access" icon={Info}>
              <p className="text-sm leading-relaxed text-muted">
                {doc.role === 'DOWNLOAD' ? 'You can preview and download the current version.' : 'You can preview this document in the app. Downloading is not allowed.'}
                {' '}You can't change, replace, rename or delete the original. The owner can remove your access at any time.
              </p>
            </Card>
          )}
        </div>

        {owner && (
          <div className="space-y-6">
            <Card title="Manage document" icon={Edit3}>
              <div className="grid gap-2">
                <Button variant="outline" onClick={() => setDialog('replace')} className="justify-start"><UploadCloud size={16} aria-hidden="true" />Replace document</Button>
                <Button variant="outline" onClick={() => setDialog('edit')} className="justify-start"><Pencil size={16} aria-hidden="true" />Edit details</Button>
                <Button to={`/app/documents/${id}/versions`} variant="outline" className="justify-start"><History size={16} aria-hidden="true" />Version history & restore</Button>
                <Button to={`/app/documents/${id}/audit`} variant="outline" className="justify-start"><ScrollText size={16} aria-hidden="true" />Audit history</Button>
                <Button variant="outline" onClick={() => setDialog('delete')} className="justify-start !text-rose hover:!border-rose hover:!bg-rose-50"><Trash2 size={16} aria-hidden="true" />Delete document</Button>
              </div>
            </Card>
            <p className="flex gap-2 px-1 text-xs leading-relaxed text-muted"><FileClock size={14} className="mt-0.5 shrink-0" aria-hidden="true" />Replacing never overwrites: previous versions stay available to you.</p>
          </div>
        )}
      </div>

      <ShareDialog open={dialog === 'share'} onClose={() => setDialog(null)} docId={id} onDone={done} />
      {owner && <EditDialog open={dialog === 'edit'} onClose={() => setDialog(null)} doc={doc} onDone={done} />}
      <ReplaceDialog open={dialog === 'replace'} onClose={() => setDialog(null)} docId={id} onDone={done} />
      <DeleteDocumentDialog open={dialog === 'delete'} onClose={() => setDialog(null)} doc={doc}
        onDone={() => { setDialog(null); toast.success('Document moved to trash.'); navigate('/app/documents', { replace: true }) }} />
      <ConfirmDialog open={!!target} onClose={() => setTarget(null)} title="Revoke access?" confirmLabel="Revoke access" danger busy={busy}
        onConfirm={async () => { if (await run(() => documentsApi.revoke(id, target.id), `Access revoked for ${target.email}.`)) { setTarget(null); reload() } }}>
        <p>{target?.full_name} will lose access immediately. Any open link stops working on their next request.</p>
      </ConfirmDialog>
    </>
  )
}
