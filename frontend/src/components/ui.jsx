import { AlertCircle, ChevronLeft, ChevronRight, Download, Eye, FileText, Inbox, Loader2, ShieldCheck, ShieldX } from 'lucide-react'
import { Link } from 'react-router-dom'
import { PERMISSION_LABELS } from '../utils/format'

export function Spinner({ label = 'Loading…' }) {
  return <div role="status" className="flex items-center justify-center gap-2 py-16 text-muted"><Loader2 className="animate-spin" size={20} aria-hidden="true" />{label}</div>
}

export function ErrorState({ error, onRetry }) {
  return (
    <div role="alert" className="rounded-2xl border border-rose/20 bg-rose-50 p-8 text-center">
      <AlertCircle className="mx-auto text-rose" size={28} aria-hidden="true" />
      <p className="mt-3 font-medium text-ink">{error?.message || 'Something went wrong.'}</p>
      {onRetry && <button type="button" onClick={onRetry} className="mt-4 rounded-lg border border-line bg-white px-4 py-2 text-sm font-semibold hover:border-brand">Try again</button>}
    </div>
  )
}

export function EmptyState({ icon: Icon = Inbox, title, children, action }) {
  return (
    <div className="rounded-2xl border border-dashed border-line bg-white px-6 py-14 text-center">
      <span className="mx-auto grid h-12 w-12 place-items-center rounded-xl bg-brand-50 text-brand"><Icon size={24} aria-hidden="true" /></span>
      <h2 className="mt-4 font-display text-lg font-semibold">{title}</h2>
      {children && <p className="mx-auto mt-1.5 max-w-md text-sm text-muted">{children}</p>}
      {action && <div className="mt-5">{action}</div>}
    </div>
  )
}

export function PageHeader({ title, subtitle, actions, back }) {
  return (
    <div className="mb-8">
      {back && <Link to={back.to} className="mb-3 inline-flex items-center gap-1 text-sm font-medium text-muted hover:text-brand"><ChevronLeft size={16} aria-hidden="true" />{back.label}</Link>}
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="min-w-0">
          <h1 className="text-3xl font-semibold">{title}</h1>
          {subtitle && <p className="mt-1.5 text-muted">{subtitle}</p>}
        </div>
        {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
      </div>
    </div>
  )
}

export function Badge({ tone = 'neutral', children, icon: Icon }) {
  const tones = { neutral: 'bg-paper text-muted', brand: 'bg-brand-50 text-brand-700', good: 'bg-mint-50 text-mint', bad: 'bg-rose-50 text-rose', dark: 'bg-ink text-white' }
  return <span className={`inline-flex items-center gap-1 whitespace-nowrap rounded-full px-2.5 py-1 text-xs font-semibold ${tones[tone]}`}>{Icon && <Icon size={13} aria-hidden="true" />}{children}</span>
}

export function PermissionBadge({ role }) {
  if (role === 'OWNER') return <Badge tone="dark">Owner</Badge>
  return <Badge tone="brand" icon={role === 'DOWNLOAD' ? Download : Eye}>{PERMISSION_LABELS[role] || role}</Badge>
}

export function IntegrityBadge({ status }) {
  if (status === 'verified') return <Badge tone="good" icon={ShieldCheck}>Checksum verified</Badge>
  if (status === 'failed') return <Badge tone="bad" icon={ShieldX}>Integrity check failed</Badge>
  if (status === 'valid') return <Badge tone="good" icon={ShieldCheck}>Valid</Badge>
  if (status === 'invalid') return <Badge tone="bad" icon={ShieldX}>Tampered</Badge>
  return <Badge>Not checked</Badge>
}

export function StatusBadge({ status }) {
  const tone = { SUCCESS: 'good', DENIED: 'bad', FAILURE: 'bad' }[status] || 'neutral'
  const label = { SUCCESS: 'Success', DENIED: 'Denied', FAILURE: 'Failure' }[status] || status
  return <Badge tone={tone}>{label}</Badge>
}

export function FileIcon({ className = '' }) {
  return <span className={`grid shrink-0 place-items-center rounded-xl bg-brand-50 text-brand ${className}`}><FileText size={22} aria-hidden="true" /></span>
}

export function Pagination({ meta, onPage }) {
  if (!meta || meta.pages <= 1) return null
  return (
    <nav aria-label="Pagination" className="mt-6 flex items-center justify-between">
      <p className="text-sm text-muted">Page {meta.page} of {meta.pages} <span className="text-muted/70">({meta.total} total)</span></p>
      <div className="flex gap-2">
        <button type="button" disabled={meta.page <= 1} onClick={() => onPage(meta.page - 1)} className="inline-flex items-center gap-1 rounded-lg border border-line bg-white px-3 py-2 text-sm font-medium hover:border-brand disabled:opacity-40"><ChevronLeft size={16} aria-hidden="true" />Previous</button>
        <button type="button" disabled={meta.page >= meta.pages} onClick={() => onPage(meta.page + 1)} className="inline-flex items-center gap-1 rounded-lg border border-line bg-white px-3 py-2 text-sm font-medium hover:border-brand disabled:opacity-40">Next<ChevronRight size={16} aria-hidden="true" /></button>
      </div>
    </nav>
  )
}

export function Card({ title, icon: Icon, children, action, className = '' }) {
  return (
    <section className={`rounded-2xl border border-line bg-white ${className}`}>
      {(title || action) && (
        <div className="flex items-center justify-between gap-3 border-b border-line px-6 py-4">
          <h2 className="flex items-center gap-2.5 font-display text-base font-semibold">{Icon && <Icon size={18} className="text-brand" aria-hidden="true" />}{title}</h2>
          {action}
        </div>
      )}
      <div className="p-6">{children}</div>
    </section>
  )
}

export function Stat({ label, value, tone = 'neutral', hint }) {
  const color = { neutral: 'text-ink', bad: 'text-rose', good: 'text-mint' }[tone]
  return (
    <div className="rounded-2xl border border-line bg-white p-5">
      <p className="text-sm text-muted">{label}</p>
      <p className={`mt-1 font-display text-3xl font-semibold ${color}`}>{value}</p>
      {hint && <p className="mt-1 text-xs text-muted">{hint}</p>}
    </div>
  )
}

export function Select({ label, value, onChange, options, className = '' }) {
  return (
    <label className={`block text-sm ${className}`}>
      <span className="mb-1.5 block font-medium">{label}</span>
      <select value={value} onChange={(e) => onChange(e.target.value)} className="block w-full rounded-lg border border-line bg-white px-3 py-2.5 text-sm shadow-sm focus:border-brand">
        {options.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
      </select>
    </label>
  )
}

export function TextInput({ label, ...props }) {
  return (
    <label className="block text-sm">
      <span className="mb-1.5 block font-medium">{label}</span>
      <input className="block w-full rounded-lg border border-line bg-white px-3 py-2.5 text-sm shadow-sm placeholder:text-muted/60 focus:border-brand" {...props} />
    </label>
  )
}
