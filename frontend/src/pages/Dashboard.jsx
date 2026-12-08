import { FolderOpen, Share2, ShieldCheck, UploadCloud } from 'lucide-react'
import { Link } from 'react-router-dom'
import Button from '../components/Button'
import { Card, EmptyState, ErrorState, FileIcon, PageHeader, PermissionBadge, Spinner, Stat } from '../components/ui'
import { useAuth } from '../context/AuthContext'
import { useApi } from '../hooks/useApi'
import { documentsApi } from '../services/documents'
import { formatBytes, formatDate } from '../utils/format'

export default function Dashboard() {
  const { user } = useAuth()
  const { data, loading, error, reload } = useApi(async () => {
    const [own, shared, summary] = await Promise.all([
      documentsApi.list({ per_page: 5 }),
      documentsApi.shared({ per_page: 1 }),
      documentsApi.summary(),
    ])
    return { own, shared, summary }
  }, [])

  return (
    <>
      <PageHeader title={`Welcome, ${user.full_name.split(' ')[0]}`} subtitle="Here is what is in your vault."
        actions={<Button to="/app/upload"><UploadCloud size={16} aria-hidden="true" />Upload document</Button>} />
      {loading && !data ? <Spinner /> : error ? <ErrorState error={error} onRetry={reload} /> : (
        <>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Stat label="My documents" value={data.own.meta.total} />
            <Stat label="Shared with me" value={data.shared.meta.total} />
            <Stat label="Shared by me" value={data.summary.shared_by_me} />
            <Stat label="Trashed files" value={data.summary.trashed_documents} />
          </div>
          <div className="mt-8 grid gap-6 lg:grid-cols-[1.6fr_1fr]">
            <Card title="Recent documents" icon={FolderOpen} action={<Link to="/app/documents" className="text-sm font-semibold text-brand hover:underline">View all</Link>}>
              {data.own.items.length === 0 ? (
                <EmptyState icon={UploadCloud} title="Nothing here yet" action={<Button to="/app/upload">Upload your first document</Button>}>Your uploads appear here.</EmptyState>
              ) : (
                <ul className="-my-3 divide-y divide-line">
                  {data.own.items.map((d) => (
                    <li key={d.id}><Link to={`/app/documents/${d.id}`} className="flex items-center gap-3 py-3 hover:text-brand">
                      <FileIcon className="h-10 w-10" />
                      <div className="min-w-0 flex-1"><p className="truncate text-sm font-semibold">{d.title}</p><p className="text-xs text-muted">{formatBytes(d.current_version.size)} · {formatDate(d.created_at)}</p></div>
                      <PermissionBadge role="OWNER" />
                    </Link></li>
                  ))}
                </ul>
              )}
            </Card>
            <div className="space-y-6">
              <Card title="Shared with me" icon={Share2}>
                <p className="text-sm text-muted">{data.shared.meta.total === 0 ? 'No one has shared a document with you yet.' : `${data.shared.meta.total} document${data.shared.meta.total === 1 ? ' is' : 's are'} shared with you.`}</p>
                <Link to="/app/shared" className="mt-3 inline-block text-sm font-semibold text-brand hover:underline">Open shared documents</Link>
              </Card>
              <Card title="Your account" icon={ShieldCheck}>
                <p className="text-sm text-muted">Signed in as <strong className="text-ink">{user.email}</strong>.</p>
                <Link to="/app/security" className="mt-3 inline-block text-sm font-semibold text-brand hover:underline">Security settings</Link>
              </Card>
            </div>
          </div>
        </>
      )}
    </>
  )
}
