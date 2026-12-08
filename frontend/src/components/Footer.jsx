import { Link } from 'react-router-dom'
import Logo from './Logo'

export default function Footer() {
  return (
    <footer className="bg-ink text-white/70">
      <div className="mx-auto grid max-w-6xl gap-10 px-5 py-14 md:grid-cols-[1.4fr_1fr_1fr]">
        <div>
          <Logo dark />
          <p className="mt-4 max-w-xs text-sm leading-relaxed">Share confidential documents with the exact access you intend, and keep proof of everything that happens to them.</p>
        </div>
        <div>
          <h2 className="font-display text-sm font-semibold text-white">Product</h2>
          <ul className="mt-4 space-y-2.5 text-sm">
            <li><a className="hover:text-white" href="#features">Features</a></li>
            <li><a className="hover:text-white" href="#how">How it works</a></li>
            <li><a className="hover:text-white" href="#permissions">Permissions</a></li>
            <li><a className="hover:text-white" href="#security">Security</a></li>
          </ul>
        </div>
        <div>
          <h2 className="font-display text-sm font-semibold text-white">Legal</h2>
          <ul className="mt-4 space-y-2.5 text-sm">
            <li><Link className="hover:text-white" to="/privacy">Privacy policy</Link></li>
            <li><Link className="hover:text-white" to="/terms">Terms of service</Link></li>
          </ul>
        </div>
      </div>
      <div className="border-t border-white/10 py-5 text-center text-xs text-white/50">© {new Date().getFullYear()} PrivacyVault. All example people and documents shown are fictional.</div>
    </footer>
  )
}
