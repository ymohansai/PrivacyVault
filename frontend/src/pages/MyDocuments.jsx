import { RotateCcw, Trash2, UploadCloud } from 'lucide-react'
import { useEffect, useState } from 'react'
import Button from '../components/Button'
import DocumentBrowser from '../components/DocumentBrowser'
import { EmptyState, ErrorState, PageHeader, Pagination, Spinner } from '../components/ui'
import { useApi } from '../hooks/useApi'
import { useToast } from '../components/Toast'
import { parseApiError } from '../services/api'
import { documentsApi } from '../services/documents'
import { formatBytes, formatDateTime, timeRemaining } from '../utils/format'

function DeletedDocuments({ onRestored }) {
  const toast = useToast()
  const [page, setPage] = useState(1)
  const [now, setNow] = useState(Date.now())
  const [restoring, setRestoring] = useState(null)
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 30_000)
    return () => clearInterval(timer)
  }, [])
  const { data, loading, error, reload } = useApi(() => documentsApi.deleted({ page, per_page: 10 }), [page])

  const restore = async (document) => {
    setRestoring(document.id)
    try {
      await documentsApi.restoreDeleted(document.id)
      toast.success(`${document.title} was restored.`)
      reload()
      onRestored()
    } catch (err) {
      toast.error(parseApiError(err).message)
      reload()
    } finally {
      setRestoring(null)
    }
  }

  return (
    <section className="mt-10">
      <PageHeader title="Recently deleted" subtitle="Deleted documents are hidden from shared users and can be restored here for 7 days. After the deadline, their file contents are permanently deleted." />
      {loading && !data ? <Spinner /> : error ? <ErrorState error={error} onRetry={reload} /> : !data.items.length ? (
        <EmptyState icon={Trash2} title="Trash is empty">Documents you delete will be available here for 7 days.</EmptyState>
      ) : (
        <>
          <ul className="divide-y divide-line overflow-hidden rounded-2xl border border-line bg-white">
            {data.items.map((document) => (
              <li key={document.id} className="flex flex-wrap items-center gap-4 px-5 py-4">
                <Trash2 className="shrink-0 text-muted" size={20} aria-hidden="true" />
                <div className="min-w-0 flex-1">
                  <p className="truncate font-semibold">{document.title}</p>
                  <p className="truncate text-sm text-muted">{document.current_version.filename} · {formatBytes(document.current_version.size)}</p>
                  <p className="mt-1 text-xs text-muted">
                    Deleted {formatDateTime(document.deleted_at)} · Restore before {formatDateTime(document.restore_until)} ({timeRemaining(document.restore_until, now)} left)
                  </p>
                </div>
                <Button variant="outline" onClick={() => restore(document)} disabled={restoring === document.id}>
                  <RotateCcw size={16} aria-hidden="true" />{restoring === document.id ? 'Restoring…' : 'Restore'}
                </Button>
              </li>
            ))}
          </ul>
          <Pagination meta={data.meta} onPage={setPage} />
        </>
      )}
    </section>
  )
}

export function MyDocuments() {
  const [refreshKey, setRefreshKey] = useState(0)

  return (
    <>
      <PageHeader title="My documents" subtitle="Documents you own. Only you can change, replace or delete them."
        actions={<Button to="/app/upload"><UploadCloud size={16} aria-hidden="true" />Upload</Button>} />
      <DocumentBrowser fetcher={documentsApi.list} refreshKey={refreshKey} />
      <DeletedDocuments onRestored={() => setRefreshKey((key) => key + 1)} />
    </>
  )
}

export function SharedWithMe() {
  return (
    <>
      <PageHeader title="Shared with me" subtitle="Documents other people have shared with you. You can only do what each permission allows." />
      <DocumentBrowser fetcher={documentsApi.shared} shared />
    </>
  )
}
