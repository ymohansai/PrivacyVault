import { useParams } from 'react-router-dom'
import AuditTable from '../../components/AuditTable'
import { Badge, ErrorState, PageHeader, Spinner } from '../../components/ui'
import { useApi } from '../../hooks/useApi'
import { adminApi } from '../../services/documents'
import { calculateAge, formatDateTime } from '../../utils/format'

export default function AdminUserDetails() {
  const { id } = useParams()
  const { data: user, loading, error, reload } = useApi(() => adminApi.user(id), [id])

  if (loading && !user) return <Spinner />
  if (error) return <ErrorState error={error} onRetry={reload} />
  const age = calculateAge(user.date_of_birth)

  return (
    <>
      <PageHeader title={user.full_name} subtitle={user.email}
        back={{ to: '/app/admin/users', label: 'User management' }} />
      <section className="mb-10 rounded-2xl border border-line bg-white p-5">
        <h2 className="mb-4 text-lg font-semibold">User details</h2>
        <dl className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <div><dt className="text-sm text-muted">Role</dt><dd className="mt-1">{user.role === 'ADMIN' ? <Badge tone="dark">Admin</Badge> : <Badge>User</Badge>}</dd></div>
          <div><dt className="text-sm text-muted">Account status</dt><dd className="mt-1">{user.is_active ? <Badge tone="good">Active</Badge> : <Badge tone="bad">Deactivated</Badge>}</dd></div>
          <div><dt className="text-sm text-muted">Created</dt><dd className="mt-1">{formatDateTime(user.created_at)}</dd></div>
          <div><dt className="text-sm text-muted">Last sign-in</dt><dd className="mt-1">{user.last_login_at ? formatDateTime(user.last_login_at) : 'Never'}</dd></div>
          <div><dt className="text-sm text-muted">Mobile number</dt><dd className="mt-1">{user.phone_number || 'Not set'}</dd></div>
          <div><dt className="text-sm text-muted">Gender</dt><dd className="mt-1">{user.gender?.replaceAll('_', ' ') || 'Not set'}</dd></div>
          <div><dt className="text-sm text-muted">Location</dt><dd className="mt-1">{user.location || 'Not set'}</dd></div>
          <div><dt className="text-sm text-muted">Date of birth</dt><dd className="mt-1">{user.date_of_birth ? `${user.date_of_birth}${age == null ? '' : ` · Age ${age}`}` : 'Not set'}</dd></div>
          <div><dt className="text-sm text-muted">Profile picture</dt><dd className="mt-1">{user.has_profile_picture ? 'Uploaded' : 'Not set'}</dd></div>
        </dl>
      </section>
      <PageHeader title="User activities" subtitle="Recorded actions performed by this user." />
      <AuditTable fetcher={(params) => adminApi.userActivity(id, params)} />
    </>
  )
}
