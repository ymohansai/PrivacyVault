import { ChevronLeft, ChevronRight, Check, Download, Eye, History, Link2, ScrollText, Share2, UserX } from 'lucide-react'
import { useCallback, useEffect, useRef, useState } from 'react'

/* ---- small illustrative visuals (sample data only) ---- */
function SharingVisual() {
  return (
    <div className="space-y-3">
      {[['Download', Download, 'Preview and download the current version'], ['View', Eye, 'Preview in the browser, no download']].map(([label, Icon, text]) => (
        <div key={label} className="flex items-center gap-3 rounded-xl border border-line bg-white p-4">
          <span className="grid h-10 w-10 place-items-center rounded-lg bg-brand-50 text-brand"><Icon size={20} aria-hidden="true" /></span>
          <div><p className="font-display text-sm font-semibold">{label}</p><p className="text-xs text-muted">{text}</p></div>
        </div>
      ))}
      <div className="flex items-center gap-3 rounded-xl border border-dashed border-line p-4 text-xs text-muted">
        <Link2 size={16} aria-hidden="true" /> No public links. Every request signs in and is checked.
      </div>
    </div>
  )
}

function RevokeVisual() {
  return (
    <div className="rounded-xl border border-line bg-white p-4 font-mono text-xs leading-7">
      <p className="text-muted">Owner revokes access</p>
      <p><span className="text-mint">200</span> DELETE …/permissions/devon</p>
      <p className="mt-2 text-muted">Devon's next request</p>
      <p><span className="font-semibold text-rose">403</span> GET …/documents/7f3a…/view</p>
      <p><span className="font-semibold text-rose">403</span> GET …/documents/7f3a…/download</p>
    </div>
  )
}

function VersionVisual() {
  const rows = [['v3', 'board-notes.pdf', 'e41b…9c07', 'Current'], ['v2', 'board-notes.pdf', '5a9d…20f1', 'Restore'], ['v1', 'board-notes.pdf', 'c7e0…b3a4', 'Restore']]
  return (
    <ul className="divide-y divide-line rounded-xl border border-line bg-white">
      {rows.map(([v, name, hash, action]) => (
        <li key={v} className="flex items-center gap-3 px-4 py-3">
          <span className="grid h-7 w-7 place-items-center rounded-md bg-ink text-xs font-semibold text-white">{v}</span>
          <div className="min-w-0 flex-1">
            <p className="truncate text-sm font-medium">{name}</p>
            <p className="font-mono text-[11px] text-muted">SHA-256 {hash}</p>
          </div>
          <span className={`inline-flex items-center gap-1 text-xs font-semibold ${action === 'Current' ? 'text-mint' : 'text-brand'}`}>
            {action === 'Current' && <Check size={13} aria-hidden="true" />}{action}
          </span>
        </li>
      ))}
    </ul>
  )
}

function ChainVisual() {
  const blocks = [['LOGIN', 'a41c'], ['DOCUMENT_SHARE', '09be'], ['DOCUMENT_VIEW', 'd7f2']]
  return (
    <div className="space-y-0">
      {blocks.map(([action, hash], i) => (
        <div key={action}>
          <div className="rounded-xl border border-line bg-white px-4 py-3">
            <p className="font-mono text-xs font-medium">{action}</p>
            <p className="mt-0.5 font-mono text-[11px] text-muted">prev {i === 0 ? '0000' : blocks[i - 1][1]} → hmac {hash}</p>
          </div>
          {i < blocks.length - 1 && <div className="mx-auto h-3 w-px bg-brand/40" aria-hidden="true" />}
        </div>
      ))}
    </div>
  )
}

export const SLIDES = [
  {
    id: 'sharing', icon: Share2, title: 'Share with exactly the access you intend',
    body: 'Invite any registered user by email and choose VIEW or DOWNLOAD. Recipients can read what you allow, and nothing more. Your original stays yours.',
    points: ['VIEW gives a read-only preview inside the app', 'DOWNLOAD adds download of the current version', 'Only you can replace, rename, restore or delete'],
    visual: SharingVisual,
  },
  {
    id: 'revocation', icon: UserX, title: 'Take access back and it ends on the next request',
    body: 'Permissions are looked up in the database on every view and download. There are no cached grants and no links that outlive a revocation.',
    points: ['Old URLs stop working the moment you revoke', 'A document ID alone never grants access', 'Each revocation is written to your audit trail'],
    visual: RevokeVisual,
  },
  {
    id: 'versions', icon: History, title: 'Every version kept and every file verified',
    body: 'Replacing a document adds a new version instead of overwriting the old one. Each version carries a SHA-256 checksum that is checked before a file is sent.',
    points: ['Previous versions are never changed', 'Restoring an old version creates a new one', 'A failed upload leaves your current version intact'],
    visual: VersionVisual,
  },
  {
    id: 'audit', icon: ScrollText, title: 'An audit trail that shows when it has been tampered with',
    body: 'Uploads, views, downloads, shares, revocations and denied attempts are recorded in a chain. Each entry is signed with a server-side key and linked to the one before it.',
    points: ['Edited, deleted or reordered entries are detected', 'Owners see activity on their own documents', 'Administrators can verify the whole chain'],
    visual: ChainVisual,
  },
]

export default function FeatureCarousel() {
  const trackRef = useRef(null)
  const [active, setActive] = useState(0)

  const slideEls = () => Array.from(trackRef.current?.querySelectorAll('[data-slide]') ?? [])

  const goTo = useCallback((index) => {
    const el = slideEls()[Math.max(0, Math.min(SLIDES.length - 1, index))]
    if (!el || !trackRef.current) return
    const track = trackRef.current
    track.scrollTo({ left: el.offsetLeft - (track.clientWidth - el.clientWidth) / 2, behavior: 'smooth' })
  }, [])

  const onScroll = useCallback(() => {
    const track = trackRef.current
    if (!track) return
    // The first/last slide can't be centred, so decide those from the scroll ends.
    if (track.scrollLeft <= 4) return setActive(0)
    if (track.scrollLeft + track.clientWidth >= track.scrollWidth - 4) return setActive(SLIDES.length - 1)
    const center = track.scrollLeft + track.clientWidth / 2
    let best = 0, bestDist = Infinity
    slideEls().forEach((el, i) => {
      const d = Math.abs(el.offsetLeft + el.clientWidth / 2 - center)
      if (d < bestDist) { best = i; bestDist = d }
    })
    setActive(best)
  }, [])

  useEffect(() => { onScroll() }, [onScroll])

  const onKeyDown = (e) => {
    if (e.key === 'ArrowRight') { e.preventDefault(); goTo(active + 1) }
    if (e.key === 'ArrowLeft') { e.preventDefault(); goTo(active - 1) }
  }

  return (
    <div role="region" aria-roledescription="carousel" aria-label="PrivacyVault features">
      <div className="mb-5 flex items-center justify-between px-5 md:px-0">
        <p className="text-sm font-medium text-muted" aria-live="polite">Feature {active + 1} of {SLIDES.length}</p>
        <div className="flex gap-2">
          <button type="button" onClick={() => goTo(active - 1)} disabled={active === 0} aria-label="Previous feature"
            className="grid h-10 w-10 place-items-center rounded-full border border-line bg-white text-ink transition-colors hover:border-brand hover:text-brand disabled:opacity-40 disabled:hover:border-line disabled:hover:text-ink"><ChevronLeft size={20} /></button>
          <button type="button" onClick={() => goTo(active + 1)} disabled={active === SLIDES.length - 1} aria-label="Next feature"
            className="grid h-10 w-10 place-items-center rounded-full border border-line bg-white text-ink transition-colors hover:border-brand hover:text-brand disabled:opacity-40 disabled:hover:border-line disabled:hover:text-ink"><ChevronRight size={20} /></button>
        </div>
      </div>

      <div ref={trackRef} onScroll={onScroll} onKeyDown={onKeyDown} tabIndex={0} aria-label="Scroll sideways or use the arrow keys"
        className="no-scrollbar relative flex snap-x snap-mandatory gap-5 overflow-x-auto scroll-smooth px-5 pb-2 md:px-0">
        {SLIDES.map((s, i) => {
          const Icon = s.icon
          const Visual = s.visual
          return (
            <article key={s.id} data-slide role="group" aria-roledescription="slide" aria-label={`${i + 1} of ${SLIDES.length}`}
              className={`grid w-[88%] shrink-0 snap-center gap-8 rounded-3xl border border-line bg-white p-7 transition-opacity duration-300 md:w-[92%] md:grid-cols-[1.1fr_1fr] md:p-10 lg:w-[86%] ${i === active ? 'opacity-100' : 'opacity-50'}`}>
              <div className="flex flex-col">
                <span className="grid h-12 w-12 place-items-center rounded-xl bg-brand text-white"><Icon size={24} aria-hidden="true" /></span>
                <h3 className="mt-6 text-2xl font-semibold leading-tight md:text-[1.75rem]">{s.title}</h3>
                <p className="mt-3 max-w-md leading-relaxed text-muted">{s.body}</p>
                <ul className="mt-6 space-y-2.5">
                  {s.points.map((p) => (
                    <li key={p} className="flex items-start gap-2.5 text-sm">
                      <Check size={16} className="mt-0.5 shrink-0 text-mint" aria-hidden="true" /><span>{p}</span>
                    </li>
                  ))}
                </ul>
              </div>
              <div className="flex items-center rounded-2xl bg-paper p-5 md:p-6"><div className="w-full"><Visual /></div></div>
            </article>
          )
        })}
      </div>

      <div className="mt-6 flex justify-center gap-2" role="tablist" aria-label="Choose a feature">
        {SLIDES.map((s, i) => (
          <button key={s.id} type="button" role="tab" aria-selected={i === active} aria-label={`Show feature ${i + 1}: ${s.title}`} onClick={() => goTo(i)}
            className={`h-2.5 rounded-full transition-all ${i === active ? 'w-8 bg-brand' : 'w-2.5 bg-line hover:bg-brand/50'}`} />
        ))}
      </div>
    </div>
  )
}
