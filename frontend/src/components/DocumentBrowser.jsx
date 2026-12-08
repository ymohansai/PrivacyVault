import { FolderOpen, Search, Share2, UploadCloud } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import Button from './Button'
import { EmptyState, ErrorState, FileIcon, PermissionBadge, Pagination, Select, Spinner, TextInput } from './ui'
import { useApi, useDebounced } from '../hooks/useApi'
import { formatBytes, formatDate } from '../utils/format'

const TYPES = [['', 'All types'], ['pdf', 'PDF'], ['docx', 'Word'], ['xlsx', 'Excel'], ['pptx', 'PowerPoint'], ['png', 'PNG'], ['jpg', 'JPG'], ['txt', 'Text'], ['csv', 'CSV']]
const SORTS = [['created_at:desc', 'Newest first'], ['created_at:asc', 'Oldest first'], ['title:asc', 'Title A–Z'], ['title:desc', 'Title Z–A'], ['size:desc', 'Largest first'], ['size:asc', 'Smallest first']]

/** Search / filter / sort / paginate list used by "My documents" and "Shared with me". */
export default function DocumentBrowser({ fetcher, shared = false, refreshKey = 0 }) {
  const [q, setQ] = useState('')
  const [type, setType] = useState('')
  const [sort, setSort] = useState('created_at:desc')
  const [from, setFrom] = useState('')
  const [to, setTo] = useState('')
  const [page, setPage] = useState(1)
  const dq = useDebounced(q)
  const [sortKey, order] = sort.split(':')
  const { data, loading, error, reload } = useApi(
    () => fetcher({ page, per_page: 10, q: dq, type, sort: sortKey, order, date_from: from || undefined, date_to: to || undefined }),
    [page, dq, type, sort, from, to, refreshKey],
  )
  const reset = (setter) => (v) => { setter(v); setPage(1) }
  const filtered = dq || type || from || to

  return (
    <>
      <div className="mb-6 grid gap-3 rounded-2xl border border-line bg-white p-4 sm:grid-cols-2 lg:grid-cols-[2fr_1fr_1fr_1fr_1fr]">
        <label className="block text-sm sm:col-span-2 lg:col-span-1">
          <span className="mb-1.5 block font-medium">Search</span>
          <span className="relative block">
            <Search size={16} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-muted" aria-hidden="true" />
            <input value={q} onChange={(e) => reset(setQ)(e.target.value)} placeholder="Title or file name" className="block w-full rounded-lg border border-line bg-white py-2.5 pl-9 pr-3 text-sm shadow-sm focus:border-brand" />
          </span>
        </label>
        <Select label="Type" value={type} onChange={reset(setType)} options={TYPES} />
        <Select label="Sort" value={sort} onChange={reset(setSort)} options={SORTS} />
        <TextInput label="From" type="date" value={from} onChange={(e) => reset(setFrom)(e.target.value)} />
        <TextInput label="To" type="date" value={to} onChange={(e) => reset(setTo)(e.target.value)} />
      </div>

      {loading && !data ? <Spinner /> : error ? <ErrorState error={error} onRetry={reload} /> : data.items.length === 0 ? (
        filtered ? <EmptyState icon={Search} title="No matching documents">Try a different search or clear the filters.</EmptyState>
          : shared ? <EmptyState icon={Share2} title="Nothing shared with you yet">When someone shares a document with your email address, it will appear here.</EmptyState>
            : <EmptyState icon={FolderOpen} title="No documents yet" action={<Button to="/app/upload"><UploadCloud size={16} aria-hidden="true" />Upload your first document</Button>}>Upload a document to store it privately and share it with other PrivacyVault users.</EmptyState>
      ) : (
        <div className={loading ? 'opacity-60 transition-opacity' : ''}>
          <ul className="divide-y divide-line overflow-hidden rounded-2xl border border-line bg-white">
            {data.items.map((d) => (
              <li key={d.id}>
                <Link to={`/app/documents/${d.id}`} className="flex items-center gap-4 px-5 py-4 transition-colors hover:bg-paper">
                  <FileIcon className="h-11 w-11" />
                  <div className="min-w-0 flex-1">
                    <p className="truncate font-semibold">{d.title}</p>
                    <p className="truncate text-sm text-muted">
                      {d.current_version.filename}
                      <span className="mx-2 text-line">|</span>{formatBytes(d.current_version.size)}
                      {shared && <><span className="mx-2 text-line">|</span>from {d.owner.full_name}</>}
                    </p>
                  </div>
                  <span className="hidden text-sm text-muted sm:block">{formatDate(d.created_at)}</span>
                  <PermissionBadge role={d.role} />
                </Link>
              </li>
            ))}
          </ul>
          <Pagination meta={data.meta} onPage={setPage} />
        </div>
      )}
    </>
  )
}
