import { Fingerprint, KeyRound, Timer } from 'lucide-react'
import Logo from '../components/Logo'

const POINTS = [
  [KeyRound, 'Access is checked on the server for every request.'],
  [Timer, 'Your session ends exactly 24 hours after you sign in.'],
  [Fingerprint, 'Every file version is verified before it is served.'],
]

export default function AuthLayout({ title, subtitle, children, footer }) {
  return (
    <div className="grid min-h-screen lg:grid-cols-[0.9fr_1.1fr]">
      <aside className="hidden flex-col justify-between bg-ink p-12 text-white lg:flex">
        <Logo dark />
        <div>
          <h2 className="max-w-sm text-3xl font-semibold leading-tight">Share documents without giving up control of them.</h2>
          <ul className="mt-10 space-y-5">
            {POINTS.map(([Icon, text]) => (
              <li key={text} className="flex items-start gap-3 text-white/80">
                <span className="grid h-9 w-9 shrink-0 place-items-center rounded-lg bg-white/10"><Icon size={18} aria-hidden="true" /></span>
                <span className="pt-1.5 text-sm leading-snug">{text}</span>
              </li>
            ))}
          </ul>
        </div>
        <p className="text-xs text-white/40">Sample people and documents in this product are fictional.</p>
      </aside>
      <main className="flex items-center justify-center bg-white px-5 py-12">
        <div className="w-full max-w-md">
          <div className="mb-8 lg:hidden"><Logo /></div>
          <h1 className="text-3xl font-semibold">{title}</h1>
          <p className="mt-2 text-muted">{subtitle}</p>
          <div className="mt-8">{children}</div>
          <div className="mt-8 text-center text-sm text-muted">{footer}</div>
        </div>
      </main>
    </div>
  )
}
