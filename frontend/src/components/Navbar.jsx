import { Menu, X } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useAuth } from '../context/AuthContext'
import Button from './Button'
import Logo from './Logo'

const links = [
  { href: '#features', label: 'Features' },
  { href: '#how', label: 'How it works' },
  { href: '#permissions', label: 'Permissions' },
  { href: '#security', label: 'Security' },
]

export default function Navbar() {
  const { user } = useAuth()
  const [scrolled, setScrolled] = useState(false)
  const [open, setOpen] = useState(false)

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 8)
    onScroll()
    window.addEventListener('scroll', onScroll, { passive: true })
    return () => window.removeEventListener('scroll', onScroll)
  }, [])

  return (
    <header className={`sticky top-0 z-40 transition-colors ${scrolled || open ? 'border-b border-line bg-white/90 backdrop-blur' : 'bg-transparent'}`}>
      <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-5">
        <Logo />
        <nav aria-label="Primary" className="hidden items-center gap-8 md:flex">
          {links.map((l) => (
            <a key={l.href} href={l.href} className="text-sm font-medium text-muted transition-colors hover:text-ink">{l.label}</a>
          ))}
        </nav>
        <div className="hidden items-center gap-2 md:flex">
          {user ? (
            <Button to="/app">Open dashboard</Button>
          ) : (
            <>
              <Button to="/login" variant="ghost">Sign in</Button>
              <Button to="/register">Create account</Button>
            </>
          )}
        </div>
        <button type="button" className="rounded-lg p-2 text-ink hover:bg-brand-50 md:hidden" aria-expanded={open}
          aria-controls="mobile-menu" aria-label={open ? 'Close menu' : 'Open menu'} onClick={() => setOpen((v) => !v)}>
          {open ? <X size={22} /> : <Menu size={22} />}
        </button>
      </div>
      {open && (
        <div id="mobile-menu" className="border-t border-line bg-white px-5 pb-5 pt-3 md:hidden">
          <nav aria-label="Mobile" className="flex flex-col">
            {links.map((l) => (
              <a key={l.href} href={l.href} onClick={() => setOpen(false)} className="rounded-lg px-2 py-3 text-base font-medium text-ink hover:bg-brand-50">{l.label}</a>
            ))}
          </nav>
          <div className="mt-3 flex gap-2">
            {user ? <Button to="/app" className="flex-1">Open dashboard</Button> : (
              <>
                <Button to="/login" variant="outline" className="flex-1">Sign in</Button>
                <Button to="/register" className="flex-1">Create account</Button>
              </>
            )}
          </div>
        </div>
      )}
    </header>
  )
}
