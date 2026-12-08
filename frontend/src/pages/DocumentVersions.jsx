import { History, RotateCcw, ShieldCheck } from 'lucide-react'
import { useState } from 'react'
import { useParams } from 'react-router-dom'
import Button from '../components/Button'
import { ConfirmDialog } from '../components/Modal'
import { useToast } from '../components/Toast'
import { Badge, EmptyState, ErrorState, IntegrityBadge, PageHeader, Spinner } from '../components/ui'
import { useApi } from '../hooks/useApi'
import { parseApiError } from '../services/api'
import { documentsApi } from '../services/documents'
import { CHANGE_LABELS, formatBytes, formatDateTime, shortHash } from '../utils/format'

export default function DocumentVersions() {
  const { id } = useParams()
  const toast = useToast()
  const { data, loading, error, reload } = useApi(() => documentsApi.versions(id), [id])
  const [status, setStatus] = useState({})
  const [restoring, setRestoring] = useState(null)
  const [busy, setBusy] = useState(false)

  if (loading && !data) return <Spinner />
  if (error) return <ErrorState error={error.code === 'FORBIDDEN' ? { message: 'Only the document owner can view version history.' } : error} onRetry={reload} />

  const verify = async (v) => {
    setStatus((s) => ({ ...s, [v.id]: 'checking' }))
    try { await documentsApi.verifyVersion(id, v.id); setStatus((s) => ({ ...s, [v.id]: 'verified' })) }
    catch (err) { setStatus((s) => ({ ...s, [v.id]: parseApiError(err).code === 'INTEGRITY_FAILURE' ? 'failed' : 'unknown' })) }
  }
  const restore = async () => {
    setBusy(true)
    try { await documentsApi.restore(id, restoring.id); toast.success(`Version ${restoring.version_number} restored as a new version.`); setRestoring(null); setStatus({}); reload() }
    catch (err) { toast.error(parseApiError(err).message); setRestoring(null) } finally { setBusy(false) }
  }

  return (
    <>
      <PageHeader title="Version history" subtitle="Every version is kept and never overwritten. Restoring creates a new version." back={{ to: `/app/documents/${id}`, label: 'Document details' }} />
      {data.items.length === 0 ? <EmptyState icon={History} title="No versions" /> : (
        <div className="overflow-x-auto rounded-2xl border border-line bg-white">
          <table className="w-full min-w-[760px] text-left text-sm">
            <thead className="bg-paper text-xs uppercase tracking-wide text-muted">
              <tr>{['Version', 'File', 'Size', 'Checksum', 'Date', 'Action', 'Integrity', ''].map((h) => <th key={h} scope="col" className="px-4 py-3 font-semibold">{h}</th>)}</tr>
            </thead>
            <tbody className="divide-y divide-line">
              {data.items.map((v) => (
                <tr key={v.id}>
                  <td className="px-4 py-3.5 font-semibold">v{v.version_number} {v.is_current && <Badge tone="good">Current</Badge>}</td>
                  <td className="max-w-[200px] truncate px-4 py-3.5">{v.filename}</td>
                  <td className="whitespace-nowrap px-4 py-3.5 text-muted">{formatBytes(v.size)}</td>
                  <td className="px-4 py-3.5 font-mono text-xs text-muted" title={v.sha256}>{shortHash(v.sha256)}</td>
                  <td className="whitespace-nowrap px-4 py-3.5 text-muted">{formatDateTime(v.created_at)}</td>
                  <td className="px-4 py-3.5">{CHANGE_LABELS[v.change_type] || v.change_type}</td>
                  <td className="px-4 py-3.5">
                    {status[v.id] && status[v.id] !== 'checking' ? <IntegrityBadge status={status[v.id]} /> : (
                      <button type="button" onClick={() => verify(v)} disabled={status[v.id] === 'checking'} className="inline-flex items-center gap-1.5 text-sm font-semibold text-brand hover:underline"><ShieldCheck size={15} aria-hidden="true" />{status[v.id] === 'checking' ? 'Checking…' : 'Verify'}</button>
                    )}
                  </td>
                  <td className="px-4 py-3.5 text-right">
                    {!v.is_current && <Button variant="outline" onClick={() => setRestoring(v)}><RotateCcw size={15} aria-hidden="true" />Restore</Button>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <ConfirmDialog open={!!restoring} onClose={() => setRestoring(null)} onConfirm={restore} busy={busy} title={`Restore version ${restoring?.version_number}?`} confirmLabel="Restore">
        <p>Version {restoring?.version_number} will be copied as a new version and become the current file. Nothing is deleted, and the integrity of the old version is checked first.</p>
      </ConfirmDialog>
    </>
  )
}
