import { Link } from 'react-router-dom'
import Footer from '../components/Footer'
import Logo from '../components/Logo'

function LegalPage({ title, children }) {
  return (
    <div className="bg-paper">
      <header className="border-b border-line bg-white"><div className="mx-auto flex h-16 max-w-3xl items-center justify-between px-5"><Logo /><Link to="/" className="text-sm font-medium text-brand hover:underline">Back to home</Link></div></header>
      <main className="mx-auto max-w-3xl px-5 py-14">
        <h1 className="text-4xl font-semibold">{title}</h1>
        <p className="mt-2 text-sm text-muted">Draft text for a development build. Have it reviewed by a qualified professional before you launch.</p>
        <div className="mt-8 space-y-6 leading-relaxed text-ink/90">{children}</div>
      </main>
      <Footer />
    </div>
  )
}

const H = ({ children }) => <h2 className="font-display text-xl font-semibold">{children}</h2>

export function Privacy() {
  return (
    <LegalPage title="Privacy policy">
      <section><H>What we collect</H><p className="mt-2">Your name, email address and a salted password hash, the documents you upload, and a record of actions taken on documents (such as views, downloads, shares and revocations).</p></section>
      <section><H>How we use it</H><p className="mt-2">To authenticate you, to enforce who can access a document, and to keep a tamper-evident security record. We do not sell your data.</p></section>
      <section><H>Cookies</H><p className="mt-2">We use one essential, HttpOnly session cookie. It carries a random identifier only and expires 24 hours after you sign in.</p></section>
      <section><H>Your choices</H><p className="mt-2">You can delete your documents at any time. Audit records may be retained for security purposes.</p></section>
    </LegalPage>
  )
}

export function Terms() {
  return (
    <LegalPage title="Terms of service">
      <section><H>Your content</H><p className="mt-2">You keep ownership of the documents you upload. You are responsible for having the right to share them.</p></section>
      <section><H>Acceptable use</H><p className="mt-2">Do not upload unlawful content or malware, and do not attempt to access documents that were not shared with you.</p></section>
      <section><H>Limits of protection</H><p className="mt-2">View-only access prevents use of the download function. It cannot prevent screenshots, screen recording or photography of a screen.</p></section>
      <section><H>Availability</H><p className="mt-2">The service is provided as is. Keep your own copies of important documents.</p></section>
    </LegalPage>
  )
}
