import { ArrowRight, Check, Database, KeyRound, Lock, Minus, ShieldAlert, Timer, UploadCloud, UserCheck, ScrollText } from 'lucide-react'
import AccessPreview from '../components/AccessPreview'
import Button from '../components/Button'
import FeatureCarousel from '../components/FeatureCarousel'
import Footer from '../components/Footer'
import Navbar from '../components/Navbar'

const STEPS = [
  { icon: UploadCloud, title: 'Upload a document', text: 'Your file goes to private storage under a random key. PrivacyVault records its SHA-256 checksum so any later change is noticed.' },
  { icon: UserCheck, title: 'Share with a permission', text: 'Enter a registered user’s email and pick VIEW or DOWNLOAD. They see it under “Shared with me” straight away.' },
  { icon: ScrollText, title: 'Revoke or review at any time', text: 'Remove access in one click, replace the file with a new version, and read the audit history of who did what.' },
]

const MATRIX = {
  columns: ['Owner', 'Download', 'View'],
  rows: [
    ['Preview in the browser', [true, true, true]],
    ['Download the original', [true, true, false]],
    ['Replace, edit details or delete', [true, false, false]],
    ['Share and revoke access', [true, false, false]],
    ['See version history and restore', [true, false, false]],
    ['Read the document’s audit history', [true, false, false]],
  ],
}

const SECURITY = [
  { icon: KeyRound, title: 'Permissions checked on the server, every time', text: 'The browser never decides who you are or what you may do. Roles and owners come from the database, and the UI only hides buttons for convenience.' },
  { icon: Timer, title: 'Sessions that end 24 hours after sign-in', text: 'The deadline is fixed when you sign in and activity does not extend it. The server enforces it, not just the cookie.' },
  { icon: Lock, title: 'Passwords stored with Argon2id', text: 'Only a salted Argon2id hash is stored. Sign-in attempts are rate limited, and every form is protected against cross-site request forgery.' },
  { icon: Database, title: 'Files never leave private storage directly', text: 'There are no public file URLs. Every view and download passes through an authenticated request and is verified against its checksum first.' },
]

function Check2({ on, label }) {
  return on
    ? <><Check size={18} className="mx-auto text-mint" aria-hidden="true" /><span className="sr-only">{label}: allowed</span></>
    : <><Minus size={18} className="mx-auto text-line" aria-hidden="true" /><span className="sr-only">{label}: not allowed</span></>
}

export default function Landing() {
  return (
    <div className="bg-paper">
      <Navbar />

      {/* Hero */}
      <section className="mx-auto grid max-w-6xl grid-cols-1 items-center gap-12 px-5 pb-20 pt-10 md:pt-16 lg:grid-cols-[1.05fr_1fr] lg:gap-16 lg:pb-28">
        <div className="hero-settle min-w-0">
          <h1 className="text-[2.6rem] font-semibold leading-[1.04] md:text-6xl">Share sensitive documents. Keep the original in your hands.</h1>
          <p className="mt-6 max-w-xl text-lg leading-relaxed text-muted">
            PrivacyVault gives people view-only or download access, lets you take it back instantly, and keeps a tamper-evident record of everything that happens to your files.
          </p>
          <div className="mt-8 flex flex-wrap gap-3">
            <Button to="/register" size="lg">Create your account <ArrowRight size={18} aria-hidden="true" /></Button>
            <Button href="#features" variant="outline" size="lg">See the features</Button>
          </div>
          <ul className="mt-10 grid max-w-lg grid-cols-2 gap-x-6 gap-y-3 text-sm text-muted">
            {['Private file storage', 'Fixed 24-hour sessions', 'SHA-256 file verification', 'Tamper-evident audit log'].map((t) => (
              <li key={t} className="flex items-center gap-2"><Check size={16} className="shrink-0 text-mint" aria-hidden="true" />{t}</li>
            ))}
          </ul>
        </div>
        <div className="hero-settle hero-settle-2 min-w-0"><AccessPreview /></div>
      </section>

      {/* Feature carousel */}
      <section id="features" className="border-y border-line bg-white py-20 md:py-28">
        <div className="mx-auto max-w-6xl">
          <div className="mb-12 max-w-2xl px-5 md:px-0">
            <h2 className="text-3xl font-semibold md:text-4xl">Four things PrivacyVault does for every document</h2>
            <p className="mt-4 text-lg text-muted">Swipe, scroll or use the arrows to go through them.</p>
          </div>
          <FeatureCarousel />
        </div>
      </section>

      {/* How it works */}
      <section id="how" className="mx-auto max-w-6xl px-5 py-20 md:py-28">
        <h2 className="max-w-xl text-3xl font-semibold md:text-4xl">From upload to revocation in three steps</h2>
        <ol className="mt-14 grid gap-10 md:grid-cols-3 md:gap-8">
          {STEPS.map((s, i) => {
            const Icon = s.icon
            return (
              <li key={s.title} className="relative border-t-2 border-ink pt-6">
                <div className="flex items-center gap-3">
                  <span className="grid h-9 w-9 place-items-center rounded-full bg-ink font-display text-sm font-semibold text-white">{i + 1}</span>
                  <Icon size={22} className="text-brand" aria-hidden="true" />
                </div>
                <h3 className="mt-5 text-xl font-semibold">{s.title}</h3>
                <p className="mt-2 leading-relaxed text-muted">{s.text}</p>
              </li>
            )
          })}
        </ol>
      </section>

      {/* Permissions */}
      <section id="permissions" className="border-y border-line bg-white py-20 md:py-28">
        <div className="mx-auto grid max-w-6xl grid-cols-1 gap-12 px-5 lg:grid-cols-[0.8fr_1.2fr] lg:gap-16">
          <div>
            <h2 className="text-3xl font-semibold md:text-4xl">Recipients can look. They can’t change your file.</h2>
            <p className="mt-4 leading-relaxed text-muted">
              Download access means a copy, not control. Someone may edit their own downloaded copy, but nothing they do can alter the original stored in PrivacyVault.
            </p>
          </div>
          <div className="relative overflow-x-auto rounded-2xl border border-line">
            <table className="w-full min-w-[480px] border-collapse text-left text-sm">
              <caption className="sr-only">What each permission level allows</caption>
              <thead>
                <tr className="bg-paper">
                  <th scope="col" className="px-5 py-4 font-display font-semibold">What you can do</th>
                  {MATRIX.columns.map((c) => <th key={c} scope="col" className="w-24 px-3 py-4 text-center font-display font-semibold">{c}</th>)}
                </tr>
              </thead>
              <tbody>
                {MATRIX.rows.map(([label, vals]) => (
                  <tr key={label} className="border-t border-line">
                    <th scope="row" className="px-5 py-4 font-medium">{label}</th>
                    {vals.map((v, i) => <td key={i} className="px-3 py-4 text-center"><Check2 on={v} label={`${MATRIX.columns[i]} - ${label}`} /></td>)}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </section>

      {/* Security */}
      <section id="security" className="mx-auto max-w-6xl px-5 py-20 md:py-28">
        <h2 className="max-w-2xl text-3xl font-semibold md:text-4xl">Security that doesn’t depend on trusting the browser</h2>
        <dl className="mt-14 grid gap-x-14 gap-y-10 md:grid-cols-2">
          {SECURITY.map((s) => {
            const Icon = s.icon
            return (
              <div key={s.title} className="flex gap-4 border-t border-line pt-6">
                <span className="mt-0.5 grid h-10 w-10 shrink-0 place-items-center rounded-lg bg-brand-50 text-brand"><Icon size={20} aria-hidden="true" /></span>
                <div>
                  <dt className="font-display text-lg font-semibold">{s.title}</dt>
                  <dd className="mt-1.5 leading-relaxed text-muted">{s.text}</dd>
                </div>
              </div>
            )
          })}
        </dl>

        <div className="mt-14 flex gap-4 rounded-2xl border border-line bg-white p-6">
          <ShieldAlert size={22} className="mt-0.5 shrink-0 text-brand" aria-hidden="true" />
          <div>
            <h3 className="font-display text-lg font-semibold">What no web application can promise</h3>
            <p className="mt-1.5 max-w-3xl leading-relaxed text-muted">
              View-only access stops the download button, not a screenshot or a phone camera. A checksum proves a file changed, not who changed it. We tell you where the limits are so you can share with realistic expectations.
            </p>
          </div>
        </div>
      </section>

      {/* Closing call to action */}
      <section className="bg-ink">
        <div className="mx-auto flex max-w-6xl flex-col items-start justify-between gap-8 px-5 py-16 md:flex-row md:items-center">
          <div>
            <h2 className="max-w-xl text-3xl font-semibold text-white md:text-4xl">Share the document. Keep the control.</h2>
            <p className="mt-3 text-white/70">Create an account and upload your first document in a couple of minutes.</p>
          </div>
          <div className="flex flex-wrap gap-3">
            <Button to="/register" variant="light" size="lg">Create your account</Button>
            <Button to="/login" variant="outline" size="lg" className="!border-white/30 !bg-transparent !text-white hover:!border-white">Sign in</Button>
          </div>
        </div>
      </section>

      <Footer />
    </div>
  )
}
