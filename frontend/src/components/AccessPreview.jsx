import { Ban, Download, Eye, FileText, RotateCcw, ShieldCheck } from 'lucide-react'
import { useState } from 'react'

const INITIAL = [
  { id: 'a', name: 'Amelia Reed', email: 'amelia.reed@example.com', permission: 'DOWNLOAD', revoked: false },
  { id: 'b', name: 'Devon Park', email: 'devon.park@example.com', permission: 'VIEW', revoked: false },
  { id: 'c', name: 'Priya Nair', email: 'priya.nair@example.com', permission: 'VIEW', revoked: false },
]

const initials = (n) => n.split(' ').map((p) => p[0]).join('')

/** Interactive sample: shows what revocation does to the recipient's next request. */
export default function AccessPreview() {
  const [rows, setRows] = useState(INITIAL)
  const [log, setLog] = useState(null)

  const revoke = (row) => {
    setRows((rs) => rs.map((r) => (r.id === row.id ? { ...r, revoked: true } : r)))
    setLog({ who: row.name, path: 'GET /documents/7f3a…/view', status: '403 Forbidden' })
  }
  const reset = () => { setRows(INITIAL); setLog(null) }
  const active = rows.filter((r) => !r.revoked).length

  return (
    <div className="rounded-2xl border border-line bg-white shadow-[0_24px_60px_-28px_rgba(14,22,48,0.35)]">
      <div className="flex items-start gap-3 border-b border-line p-5">
        <div className="grid h-11 w-11 shrink-0 place-items-center rounded-xl bg-brand-50 text-brand"><FileText size={22} aria-hidden="true" /></div>
        <div className="min-w-0 flex-1">
          <p className="truncate font-display text-base font-semibold">Q3-board-notes.pdf</p>
          <p className="mt-0.5 text-sm text-muted">Version 3 of 3</p>
        </div>
        <span className="inline-flex items-center gap-1.5 rounded-full bg-mint-50 px-2.5 py-1 text-xs font-semibold text-mint">
          <ShieldCheck size={14} aria-hidden="true" /> Checksum verified
        </span>
      </div>

      <div className="p-5">
        <div className="mb-3 flex items-center justify-between">
          <h3 className="font-display text-sm font-semibold">Shared with {active} {active === 1 ? 'person' : 'people'}</h3>
          <button type="button" onClick={reset} className="inline-flex items-center gap-1.5 rounded-md px-2 py-1 text-xs font-medium text-muted hover:bg-paper hover:text-ink">
            <RotateCcw size={13} aria-hidden="true" /> Reset sample
          </button>
        </div>
        <ul className="divide-y divide-line">
          {rows.map((r) => (
            <li key={r.id} className="flex items-center gap-3 py-3">
              <span className={`grid h-9 w-9 shrink-0 place-items-center rounded-full text-xs font-semibold ${r.revoked ? 'bg-paper text-muted' : 'bg-ink text-white'}`}>{initials(r.name)}</span>
              <div className="min-w-0 flex-1">
                <p className={`truncate text-sm font-semibold ${r.revoked ? 'text-muted line-through' : ''}`}>{r.name}</p>
                <p className="truncate text-xs text-muted">{r.email}</p>
              </div>
              {r.revoked ? (
                <span className="inline-flex items-center gap-1 rounded-full bg-rose-50 px-2.5 py-1 text-xs font-semibold text-rose"><Ban size={13} aria-hidden="true" /> Revoked</span>
              ) : (
                <>
                  <span className="inline-flex items-center gap-1 rounded-full bg-brand-50 px-2.5 py-1 text-xs font-semibold text-brand-700">
                    {r.permission === 'DOWNLOAD' ? <Download size={13} aria-hidden="true" /> : <Eye size={13} aria-hidden="true" />}
                    {r.permission === 'DOWNLOAD' ? 'Download' : 'View'}
                  </span>
                  <button type="button" onClick={() => revoke(r)} aria-label={`Revoke access for ${r.name}`}
                    className="rounded-lg border border-line px-2.5 py-1.5 text-xs font-semibold text-ink transition-colors hover:border-rose hover:bg-rose-50 hover:text-rose">Revoke</button>
                </>
              )}
            </li>
          ))}
        </ul>
      </div>

      <div className="rounded-b-2xl border-t border-line bg-paper px-5 py-3.5" aria-live="polite">
        {log ? (
          <p className="font-mono text-xs leading-relaxed text-ink">
            <span className="text-muted">{log.who}'s next request</span><br />
            {log.path} <span className="font-semibold text-rose">{log.status}</span>
          </p>
        ) : (
          <p className="text-xs text-muted">Interactive sample. Press Revoke and see what the recipient gets next.</p>
        )}
      </div>
    </div>
  )
}
