import { Activity, BadgeCheck, FileSearch, ShieldAlert, ShieldCheck, ShieldX, Users as UsersIcon } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import Button from '../../components/Button'
import AuditTable from '../../components/AuditTable'
import { ConfirmDialog } from '../../components/Modal'
import { useToast } from '../../components/Toast'
import { Badge, Card, EmptyState, ErrorState, IntegrityBadge, PageHeader, Pagination, Spinner, Stat, StatusBadge } from '../../components/ui'
import { useAuth } from '../../context/AuthContext'
import { useApi, useDebounced } from '../../hooks/useApi'
import { parseApiError } from '../../services/api'
import { adminApi, documentsApi } from '../../services/documents'
import { actionLabel, formatBytes, formatDateTime } from '../../utils/format'

function EventList({ items, empty }) {
  if (!items.length) return <p className="text-sm text-muted">{empty}</p>
  return (
    <ul className="divide-y divide-line">
      {items.map((e) => (
        <li key={e.id} className="flex flex-wrap items-center gap-x-3 gap-y-1 py-3 text-sm">
          <StatusBadge status={e.status} />
          <span className="font-medium">{actionLabel(e.action, e.metadata)}</span>
          <span className="text-muted">{e.actor ? e.actor.email : 'unknown'}{e.document ? ` on “${e.document.title}”` : ''}</span>
          <time className="ml-auto text-xs text-muted">{formatDateTime(e.created_at)}</time>
        </li>
      ))}
    </ul>
  )
}

export function AdminDashboard() {
  const { data: d, loading, error, reload } = useApi(async () => {
    const [platform, personal] = await Promise.all([adminApi.dashboard(), documentsApi.summary()])
    return { ...platform, ...personal }
  }, [])
  if (loading && !d) return <Spinner />
  if (error) return <ErrorState error={error} onRetry={reload} />
  const chain = d.audit_integrity
  return (
    <>
      <PageHeader title="Admin dashboard" subtitle="Platform activity from real records. Metadata only: administrators can't open users’ files." />
      <div className={`mb-6 flex items-start gap-3 rounded-2xl border p-5 ${chain.valid ? 'border-mint/30 bg-mint-50' : 'border-rose/30 bg-rose-50'}`} role={chain.valid ? 'status' : 'alert'}>
        {chain.valid ? <ShieldCheck className="mt-0.5 text-mint" aria-hidden="true" /> : <ShieldX className="mt-0.5 text-rose" aria-hidden="true" />}
        <div>
          <p className="font-display font-semibold">{chain.valid ? 'Audit chain verified' : 'Audit chain verification FAILED'}</p>
          <p className="text-sm text-muted">{chain.valid ? `${chain.checked} entries checked. No tampering detected.` : `${chain.reason}${chain.first_invalid_sequence ? ` (at entry ${chain.first_invalid_sequence})` : ''}. Investigate immediately.`}</p>
        </div>
      </div>
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Stat label="Registered users" value={d.total_users} />
        <Stat label="Active users" value={d.active_users} />
        <Stat label="Documents" value={d.total_documents} />
        <Stat label="Documents shared" value={d.shared_documents} />
        <Stat label="Shared by me" value={d.shared_by_me} />
        <Stat label="Trashed files" value={d.trashed_documents} />
        <Stat label="Revoked permissions" value={d.revoked_permissions} />
        <Stat label="Blocked modification attempts" value={d.unauthorized_modification_attempts} tone={d.unauthorized_modification_attempts ? 'bad' : 'neutral'} />
        <Stat label="Integrity failures" value={d.integrity_failures} tone={d.integrity_failures ? 'bad' : 'good'} />
        <Stat label="Audit entries" value={chain.checked} />
      </div>
      <div className="mt-8 grid gap-6 lg:grid-cols-2">
        <Card title="Recent security events" icon={ShieldAlert}><EventList items={d.recent_security_events} empty="No denied or failed events recorded." /></Card>
        <Card title="Recent sign-ins" icon={Activity}><EventList items={d.recent_logins} empty="No sign-ins recorded." /></Card>
      </div>
    </>
  )
}

export function AdminUsers() {
  const { user: me } = useAuth()
  const toast = useToast()
  const [q, setQ] = useState('')
  const [page, setPage] = useState(1)
  const [confirm, setConfirm] = useState(null)
  const [busy, setBusy] = useState(false)
  const dq = useDebounced(q)
  const { data, loading, error, reload } = useApi(() => adminApi.users({ q: dq, page, per_page: 15 }), [dq, page])

  const apply = async () => {
    setBusy(true)
    try { await adminApi.updateUser(confirm.user.id, confirm.change); toast.success('User updated.'); setConfirm(null); reload() }
    catch (err) { toast.error(parseApiError(err).message); setConfirm(null) } finally { setBusy(false) }
  }
  const describe = (c) => c && (c.change.is_active ? `Reactivate ${c.user.email}?` : `Deactivate ${c.user.email}? Their sessions end immediately.`)

  return (
    <>
      <PageHeader title="User management" subtitle="Activate or deactivate user accounts. The single administrator role is permanent." />
      <label className="mb-6 block max-w-sm text-sm"><span className="mb-1.5 block font-medium">Search users</span>
        <input value={q} onChange={(e) => { setQ(e.target.value); setPage(1) }} placeholder="Name or email" className="block w-full rounded-lg border border-line bg-white px-3 py-2.5 text-sm shadow-sm focus:border-brand" /></label>
      {loading && !data ? <Spinner /> : error ? <ErrorState error={error} onRetry={reload} /> : data.items.length === 0 ? <EmptyState icon={UsersIcon} title="No users found" /> : (
        <>
          <div className="overflow-x-auto rounded-2xl border border-line bg-white">
            <table className="w-full min-w-[720px] text-left text-sm">
              <thead className="bg-paper text-xs uppercase tracking-wide text-muted"><tr>{['User', 'Role', 'Status', 'Last sign-in', ''].map((h) => <th key={h} scope="col" className="px-4 py-3 font-semibold">{h}</th>)}</tr></thead>
              <tbody className="divide-y divide-line">
                {data.items.map((u) => {
                  const self = u.id === me.id
                  return (
                    <tr key={u.id}>
                      <td className="px-4 py-3.5"><Link to={`/app/admin/users/${u.id}`} className="font-medium text-brand hover:underline">{u.full_name}</Link>{self && <span className="ml-2 text-xs text-muted">(you)</span>}<span className="block text-xs text-muted">{u.email}</span></td>
                      <td className="px-4 py-3.5">{u.role === 'ADMIN' ? <Badge tone="dark">Admin</Badge> : <Badge>User</Badge>}</td>
                      <td className="px-4 py-3.5">{u.is_active ? <Badge tone="good">Active</Badge> : <Badge tone="bad">Deactivated</Badge>}</td>
                      <td className="whitespace-nowrap px-4 py-3.5 text-muted">{u.last_login_at ? formatDateTime(u.last_login_at) : 'Never'}</td>
                      <td className="px-4 py-3.5"><div className="flex justify-end gap-2">
                        {u.role !== 'ADMIN' && <Button variant="outline" disabled={self} onClick={() => setConfirm({ user: u, change: { is_active: !u.is_active } })} className={u.is_active ? '!text-rose' : ''}>{u.is_active ? 'Deactivate' : 'Reactivate'}</Button>}
                      </div></td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
          <Pagination meta={data.meta} onPage={setPage} />
        </>
      )}
      <ConfirmDialog open={!!confirm} onClose={() => setConfirm(null)} onConfirm={apply} busy={busy} title="Confirm change" confirmLabel="Confirm" danger={confirm && 'is_active' in confirm.change && !confirm.change.is_active}><p>{describe(confirm)}</p></ConfirmDialog>
    </>
  )
}

export function AdminDocuments() {
  const [q, setQ] = useState('')
  const [page, setPage] = useState(1)
  const dq = useDebounced(q)
  const { data, loading, error, reload } = useApi(() => adminApi.documents({ q: dq, page, per_page: 15 }), [dq, page])
  return (
    <>
      <PageHeader title="All documents" subtitle="Metadata only. There is no administrator access to file contents or ownership." />
      <label className="mb-6 block max-w-sm text-sm"><span className="mb-1.5 block font-medium">Search by title</span>
        <input value={q} onChange={(e) => { setQ(e.target.value); setPage(1) }} className="block w-full rounded-lg border border-line bg-white px-3 py-2.5 text-sm shadow-sm focus:border-brand" /></label>
      {loading && !data ? <Spinner /> : error ? <ErrorState error={error} onRetry={reload} /> : data.items.length === 0 ? <EmptyState icon={FileSearch} title="No documents" /> : (
        <>
          <div className="overflow-x-auto rounded-2xl border border-line bg-white">
            <table className="w-full min-w-[720px] text-left text-sm">
              <thead className="bg-paper text-xs uppercase tracking-wide text-muted"><tr>{['Title', 'Owner', 'Type', 'Size', 'Version', 'Created', 'State'].map((h) => <th key={h} scope="col" className="px-4 py-3 font-semibold">{h}</th>)}</tr></thead>
              <tbody className="divide-y divide-line">
                {data.items.map((d) => (
                  <tr key={d.id}>
                    <td className="max-w-[220px] truncate px-4 py-3.5 font-medium"><Link to={`/app/admin/documents/${d.id}/audit`} className="text-brand hover:underline">{d.title}</Link></td>
                    <td className="px-4 py-3.5">{d.owner.full_name}<span className="block text-xs text-muted">{d.owner.email}</span></td>
                    <td className="px-4 py-3.5 uppercase text-muted">{d.extension}</td>
                    <td className="px-4 py-3.5 text-muted">{formatBytes(d.size)}</td>
                    <td className="px-4 py-3.5 text-muted">v{d.version_number}</td>
                    <td className="whitespace-nowrap px-4 py-3.5 text-muted">{formatDateTime(d.created_at)}</td>
                    <td className="px-4 py-3.5">{d.purged ? <Badge tone="bad">Permanently deleted</Badge> : d.deleted ? <Badge tone="bad">In recovery period</Badge> : <Badge tone="good">Active</Badge>}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <Pagination meta={data.meta} onPage={setPage} />
        </>
      )}
    </>
  )
}

export function AdminAuditLogs() {
  return (<><PageHeader title="Platform audit logs" subtitle="Every recorded event across PrivacyVault." /><AuditTable fetcher={adminApi.auditLogs} /></>)
}

export function AdminSecurityEvents() {
  return (<><PageHeader title="Security monitoring" subtitle="Denied attempts and integrity failures." /><AuditTable fetcher={adminApi.securityEvents} showStatusFilter={false} /></>)
}

export function AdminUnauthorized() {
  return (
    <>
      <PageHeader title="Unauthorized modification monitoring" subtitle="Attempts to change, delete or re-share documents by people who are not the owner." />
      <AuditTable fetcher={adminApi.securityEvents} showStatusFilter={false}
        actions={['UNAUTHORIZED_DOCUMENT_MODIFICATION', 'UNAUTHORIZED_DOCUMENT_DELETION', 'UNAUTHORIZED_PERMISSION_CHANGE', 'UNAUTHORIZED_DOCUMENT_ACCESS', 'SESSION_EXPIRED_ACCESS_ATTEMPT']} />
    </>
  )
}

export function AdminIntegrity() {
  return (<><PageHeader title="Document integrity monitoring" subtitle="Files whose stored bytes did not match their SHA-256 checksum. These were never served." /><AuditTable fetcher={adminApi.integrityFailures} showStatusFilter={false} actions={['DOCUMENT_INTEGRITY_FAILURE']} defaultAction="DOCUMENT_INTEGRITY_FAILURE" /></>)
}

export function AdminAuditVerify() {
  const [result, setResult] = useState(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  const run = async () => {
    setBusy(true); setError(null)
    try { setResult({ ...(await adminApi.verifyAudit()), at: new Date().toISOString() }) } catch (err) { setError(parseApiError(err)) } finally { setBusy(false) }
  }
  return (
    <>
      <PageHeader title="Audit integrity verification" subtitle="Recomputes every HMAC in the audit chain and compares the head with external anchors."
        actions={<Button onClick={run} disabled={busy}><BadgeCheck size={16} aria-hidden="true" />{busy ? 'Verifying…' : 'Run verification'}</Button>} />
      {error && <ErrorState error={error} onRetry={run} />}
      {result && (
        <Card title="Result" icon={result.valid ? ShieldCheck : ShieldX}>
          <div role={result.valid ? 'status' : 'alert'} className={`mb-5 rounded-xl p-4 text-sm font-medium ${result.valid ? 'bg-mint-50 text-mint' : 'bg-rose-50 text-rose'}`}>
            {result.valid ? 'Chain intact: no changed, missing, inserted or reordered entries were found.' : `Tampering detected: ${result.reason}${result.first_invalid_sequence ? `, starting at entry ${result.first_invalid_sequence}` : ''}.`}
          </div>
          <dl className="grid gap-4 text-sm sm:grid-cols-2">
            <div><dt className="text-muted">Entries checked</dt><dd className="font-medium">{result.checked}</dd></div>
            <div><dt className="text-muted">Latest entry number</dt><dd className="font-medium">{result.latest_sequence}</dd></div>
            <div><dt className="text-muted">External anchors checked</dt><dd className="font-medium">{result.anchors.checked} ({result.anchors.ok ? 'all match' : 'MISMATCH'})</dd></div>
            <div><dt className="text-muted">Verified at</dt><dd className="font-medium">{formatDateTime(result.at)}</dd></div>
            <div className="sm:col-span-2"><dt className="text-muted">Chain head (HMAC-SHA256)</dt><dd className="break-all font-mono text-xs">{result.latest_hash}</dd></div>
          </dl>
        </Card>
      )}
      <Card title="What this can and can’t show" icon={ShieldAlert} className="mt-6">
        <ul className="list-disc space-y-1.5 pl-5 text-sm text-muted">
          <li>Detects edited, deleted, reordered and inserted entries, as long as the HMAC key stays secret.</li>
          <li>Someone with database access <strong className="text-ink">and</strong> the key could rebuild the chain. Anchors stored outside the database (see <code>flask audit-anchor</code>) catch that.</li>
          <li>Removing the very newest entries is caught by the chain state and by anchors, not by the chain alone.</li>
        </ul>
      </Card>
    </>
  )
}
