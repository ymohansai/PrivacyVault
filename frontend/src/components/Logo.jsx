import { Link } from 'react-router-dom'

export function LogoMark({ className = 'h-8 w-8' }) {
  return (
    <svg viewBox="0 0 32 32" className={className} aria-hidden="true">
      <rect width="32" height="32" rx="8" fill="#3d4fe0" />
      <path d="M16 6l8 3v6.5c0 5-3.4 8.6-8 10.5-4.6-1.9-8-5.5-8-10.5V9l8-3z" fill="#fff" fillOpacity=".16" />
      <path d="M12.5 16l2.6 2.6 4.6-5" fill="none" stroke="#fff" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  )
}

export default function Logo({ to = '/', dark = false }) {
  return (
    <Link to={to} className="inline-flex items-center gap-2.5" aria-label="PrivacyVault home">
      <LogoMark />
      <span className={`font-display text-xl font-semibold tracking-tight ${dark ? 'text-white' : 'text-ink'}`}>PrivacyVault</span>
    </Link>
  )
}
