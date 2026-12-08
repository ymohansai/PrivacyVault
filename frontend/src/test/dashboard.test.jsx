import { render, screen, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import Dashboard from '../pages/Dashboard'
import { AdminDashboard } from '../pages/admin/AdminPages'
import { adminApi, documentsApi } from '../services/documents'

vi.mock('../context/AuthContext', () => ({
  useAuth: () => ({ user: { full_name: 'Alice Example', email: 'alice@example.com' } }),
}))

const emptyDocuments = { items: [], meta: { page: 1, per_page: 5, total: 0, pages: 1 } }

describe('dashboard summary cards', () => {
  afterEach(() => vi.restoreAllMocks())

  it('shows shared-by-me and trash counts on the user dashboard instead of session expiry', async () => {
    vi.spyOn(documentsApi, 'list').mockResolvedValue(emptyDocuments)
    vi.spyOn(documentsApi, 'shared').mockResolvedValue({ ...emptyDocuments, meta: { ...emptyDocuments.meta, total: 2 } })
    vi.spyOn(documentsApi, 'summary').mockResolvedValue({ shared_by_me: 3, trashed_documents: 1 })

    render(<MemoryRouter><Dashboard /></MemoryRouter>)

    const shared = await screen.findByText('Shared by me')
    expect(within(shared.parentElement).getByText('3')).toBeInTheDocument()
    const trash = screen.getByText('Trashed files')
    expect(within(trash.parentElement).getByText('1')).toBeInTheDocument()
    expect(screen.queryByText('Session ends in')).not.toBeInTheDocument()
  })

  it('shows the same personal counts alongside platform metrics on the admin dashboard', async () => {
    vi.spyOn(adminApi, 'dashboard').mockResolvedValue({
      total_users: 3,
      active_users: 2,
      total_documents: 4,
      shared_documents: 2,
      revoked_permissions: 1,
      unauthorized_modification_attempts: 0,
      integrity_failures: 0,
      audit_integrity: { valid: true, checked: 5 },
      recent_security_events: [],
      recent_logins: [],
    })
    vi.spyOn(documentsApi, 'summary').mockResolvedValue({ shared_by_me: 2, trashed_documents: 1 })

    render(<MemoryRouter><AdminDashboard /></MemoryRouter>)

    const shared = await screen.findByText('Shared by me')
    expect(within(shared.parentElement).getByText('2')).toBeInTheDocument()
    const trash = screen.getByText('Trashed files')
    expect(within(trash.parentElement).getByText('1')).toBeInTheDocument()
  })
})
