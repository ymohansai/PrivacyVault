import { Activity, FileSearch, FolderOpen, LayoutDashboard, LogOut, ScrollText, Settings, Share2, ShieldAlert, ShieldCheck, ShieldX, UploadCloud, UserRound, Users } from 'lucide-react'
import { NavLink, Outlet, useNavigate } from 'react-router-dom'
import Logo from '../components/Logo'
import { ToastProvider } from '../components/Toast'
import { useAuth } from '../context/AuthContext'

const USER_NAV = [
  { to: '/app', label: 'Dashboard', icon: LayoutDashboard, end: true },
  { to: '/app/documents', label: 'My documents', icon: FolderOpen },
  { to: '/app/activities', label: 'My Activities', icon: Activity },
  { to: '/app/shared', label: 'Shared with me', icon: Share2 },
  { to: '/app/upload', label: 'Upload', icon: UploadCloud },
]
const ACCOUNT_NAV = [
  { to: '/app/profile', label: 'Profile', icon: UserRound },
  { to: '/app/security', label: 'Security', icon: Settings },
]
const ADMIN_NAV = [
  { to: '/app/admin', label: 'Overview', icon: Activity, end: true },
  { to: '/app/admin/users', label: 'Users', icon: Users },
  { to: '/app/admin/documents', label: 'All documents', icon: FileSearch },
  { to: '/app/admin/audit', label: 'Audit logs', icon: ScrollText },
  { to: '/app/admin/security', label: 'Security events', icon: ShieldAlert },
  { to: '/app/admin/unauthorized', label: 'Blocked attempts', icon: ShieldX },
  { to: '/app/admin/integrity', label: 'File integrity', icon: ShieldCheck },
  { to: '/app/admin/verify', label: 'Verify audit chain', icon: ShieldCheck },
]

function Section({ title, items }) {
  return (
    <div>
      <p className="mb-1 mt-5 hidden px-3 text-[11px] font-semibold uppercase tracking-wider text-white/40 md:block">{title}</p>
      <div className="flex gap-1 md:flex-col">
        {items.map(({ to, label, icon: Icon, end }) => (
          <NavLink key={to} to={to} end={end}
            className={({ isActive }) => `flex shrink-0 items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors ${isActive ? 'bg-white/10 text-white' : 'text-white/70 hover:bg-white/5 hover:text-white'}`}>
            <Icon size={18} aria-hidden="true" /> {label}
          </NavLink>
        ))}
      </div>
    </div>
  )
}

export default function AppLayout() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  const onLogout = async () => { await logout(); navigate('/login', { replace: true }) }

  return (
    <ToastProvider>
      <div className="min-h-screen md:grid md:grid-cols-[250px_1fr]">
        <aside className="flex flex-col bg-ink px-4 py-5 text-white md:sticky md:top-0 md:h-screen md:overflow-y-auto">
          <div className="px-2"><Logo to="/app" dark /></div>
          <nav aria-label="Application" className="mt-2 flex gap-4 overflow-x-auto md:flex-1 md:flex-col md:gap-0 md:overflow-visible">
            <Section title="Documents" items={USER_NAV} />
            <Section title="Account" items={ACCOUNT_NAV} />
            {user.role === 'ADMIN' && <Section title="Administration" items={ADMIN_NAV} />}
          </nav>
          <div className="mt-4 hidden border-t border-white/10 pt-4 md:block">
            <p className="truncate px-2 text-sm font-medium">{user.full_name}</p>
            <p className="truncate px-2 text-xs text-white/50">{user.email}</p>
            <button type="button" onClick={onLogout} className="mt-3 flex w-full items-center gap-3 rounded-lg px-3 py-2.5 text-sm text-white/70 hover:bg-white/5 hover:text-white"><LogOut size={18} aria-hidden="true" /> Sign out</button>
          </div>
        </aside>
        <main className="min-w-0 bg-paper">
          <div className="flex items-center justify-between border-b border-line bg-white px-6 py-3 md:hidden">
            <span className="truncate text-sm text-muted">{user.email}</span>
            <button type="button" onClick={onLogout} className="inline-flex items-center gap-2 text-sm font-medium"><LogOut size={16} aria-hidden="true" /> Sign out</button>
          </div>
          <div className="mx-auto max-w-6xl px-6 py-10"><Outlet /></div>
        </main>
      </div>
    </ToastProvider>
  )
}
