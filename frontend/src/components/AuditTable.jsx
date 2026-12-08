import { ScrollText, Search } from 'lucide-react'
import { useState } from 'react'
import { EmptyState, ErrorState, IntegrityBadge, Pagination, Select, Spinner, StatusBadge, TextInput } from './ui'
import { useApi, useDebounced } from '../hooks/useApi'
import { ACTION_LABELS, actionLabel, formatBytes, formatDateTime } from '../utils/format'

const SKIP = new Set(['version_number'])
const META_LABELS = {
  recipient_name: 'Shared with',
  recipient_email: 'Recipient email',
  user_name: 'User',
  user_email: 'User email',
  account_status: 'Account status',
  role_change: 'Role change',
}
const formatMetaValue = (key, value) => key === 'size' && typeof value === 'number'
  ? formatBytes(value)
  : typeof value === 'object' ? JSON.stringify(value) : String(value)

function MetaList({ meta }) {
  const entries = Object.entries(meta || {}).filter(([k]) => !SKIP.has(k) && !(k === 'recipient' && meta.recipient_name))
  if (!entries.length) return <span className="text-muted">None</span>
  return (
    <dl className="space-y-0.5 text-xs">
      {entries.map(([k, v]) => (
        <div key={k} className="flex gap-1.5"><dt className="text-muted">{META_LABELS[k] || k.replaceAll('_', ' ')}:</dt><dd className="break-all font-medium">{formatMetaValue(k, v)}</dd></div>
      ))}
    </dl>
  )
}

/** Shared by the document audit page and every admin log view. `actions` limits the action filter list. */
export default function AuditTable({ fetcher, actions = Object.keys(ACTION_LABELS), showDocument = true, defaultAction = '', defaultStatus = '', showStatusFilter = true }) {
  const [q, setQ] = useState('')
  const [action, setAction] = useState(defaultAction)
  const [status, setStatus] = useState(defaultStatus)
  const [from, setFrom] = useState('')
  const [to, setTo] = useState('')
  const [page, setPage] = useState(1)
  const dq = useDebounced(q)
  const { data, loading, error, reload } = useApi(
    () => fetcher({ page, per_page: 15, q: dq, action, status, date_from: from || undefined, date_to: to || undefined }),
    [page, dq, action, status, from, to],
  )
  const reset = (set) => (v) => { set(v); setPage(1) }

  return (
    <>
      <div className="mb-6 grid gap-3 rounded-2xl border border-line bg-white p-4 sm:grid-cols-2 lg:grid-cols-5">
        <label className="block text-sm"><span className="mb-1.5 block font-medium">Search</span>
          <span className="relative block"><Search size={16} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-muted" aria-hidden="true" />
            <input value={q} onChange={(e) => reset(setQ)(e.target.value)} placeholder="Person or action" className="block w-full rounded-lg border border-line bg-white py-2.5 pl-9 pr-3 text-sm shadow-sm focus:border-brand" /></span></label>
        <Select label="Action" value={action} onChange={reset(setAction)} options={[['', 'All actions'], ...actions.map((a) => [a, actionLabel(a)])]} />
        {showStatusFilter ? <Select label="Status" value={status} onChange={reset(setStatus)} options={[['', 'Any status'], ['SUCCESS', 'Success'], ['DENIED', 'Denied'], ['FAILURE', 'Failure']]} /> : <div />}
        <TextInput label="From" type="date" value={from} onChange={(e) => reset(setFrom)(e.target.value)} />
        <TextInput label="To" type="date" value={to} onChange={(e) => reset(setTo)(e.target.value)} />
      </div>
      {loading && !data ? <Spinner /> : error ? <ErrorState error={error} onRetry={reload} /> : data.items.length === 0 ? (
        <EmptyState icon={ScrollText} title="No matching events">Nothing has been recorded for these filters yet.</EmptyState>
      ) : (
        <div className={loading ? 'opacity-60' : ''}>
          <div className="overflow-x-auto rounded-2xl border border-line bg-white">
            <table className="w-full min-w-[900px] text-left text-sm">
              <thead className="bg-paper text-xs uppercase tracking-wide text-muted">
                <tr>{['When', 'Who', 'Action', ...(showDocument ? ['Document'] : []), 'Ver.', 'Status', 'Details', 'Integrity'].map((h) => <th key={h} scope="col" className="px-4 py-3 font-semibold">{h}</th>)}</tr>
              </thead>
              <tbody className="divide-y divide-line align-top">
                {data.items.map((e) => (
                  <tr key={e.id}>
                    <td className="whitespace-nowrap px-4 py-3.5 text-muted">{formatDateTime(e.created_at)}</td>
                    <td className="px-4 py-3.5">{e.actor ? <><span className="font-medium">{e.actor.full_name}</span><span className="block text-xs text-muted">{e.actor.email}</span></> : <span className="text-muted">Unknown</span>}</td>
                    <td className="px-4 py-3.5 font-medium">{actionLabel(e.action, e.metadata)}</td>
                    {showDocument && <td className="max-w-[180px] truncate px-4 py-3.5">{e.document?.title || <span className="text-muted">None</span>}</td>}
                    <td className="px-4 py-3.5 text-muted">{e.version_number ? `v${e.version_number}` : ''}</td>
                    <td className="px-4 py-3.5"><StatusBadge status={e.status} /></td>
                    <td className="max-w-[260px] px-4 py-3.5"><MetaList meta={e.metadata} /></td>
                    <td className="px-4 py-3.5"><IntegrityBadge status={e.integrity} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <Pagination meta={data.meta} onPage={setPage} />
        </div>
      )}
    </>
  )
}
