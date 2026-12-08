import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { ToastProvider } from '../components/Toast'
import { AuthProvider } from '../context/AuthContext'
import { MyDocuments } from '../pages/MyDocuments'
import { MyActivities } from '../pages/MyActivities'
import { AdminDocuments, AdminUsers } from '../pages/admin/AdminPages'
import { authService } from '../services/auth'
import { adminApi, documentsApi } from '../services/documents'

const emptyPage = { items: [], meta: { page: 1, per_page: 10, total: 0, pages: 1 } }

describe('user recovery and activity pages', () => {
  afterEach(() => vi.restoreAllMocks())

  it('shows the 7-day restore deadline and restores a deleted file from My documents', async () => {
    const document = {
      id: 'doc-1',
      title: 'Board notes',
      deleted_at: '2026-12-01T10:00:00Z',
      restore_until: '2026-12-08T10:00:00Z',
      current_version: { filename: 'notes.pdf', size: 2048 },
    }
    const list = vi.spyOn(documentsApi, 'list')
      .mockResolvedValueOnce(emptyPage)
      .mockResolvedValue({ ...emptyPage, items: [{ ...document, created_at: document.deleted_at, role: 'OWNER' }], meta: { ...emptyPage.meta, total: 1 } })
    vi.spyOn(documentsApi, 'deleted')
      .mockResolvedValueOnce({ ...emptyPage, items: [document], meta: { ...emptyPage.meta, total: 1 } })
      .mockResolvedValue(emptyPage)
    const restore = vi.spyOn(documentsApi, 'restoreDeleted').mockResolvedValue({})

    render(<MemoryRouter><ToastProvider><MyDocuments /></ToastProvider></MemoryRouter>)

    expect(await screen.findByText(/restore before/i)).toBeInTheDocument()
    await screen.findByText(/after the deadline, their file contents are permanently deleted/i)
    fireEvent.click(screen.getByRole('button', { name: /restore/i }))

    await waitFor(() => expect(restore).toHaveBeenCalledWith('doc-1'))
    expect(await screen.findByRole('link', { name: /Board notes/ })).toBeInTheDocument()
    expect(await screen.findByText('Trash is empty')).toBeInTheDocument()
    expect(list).toHaveBeenCalledTimes(2)
  })

  it('renders the separate My Activities page', async () => {
    vi.spyOn(documentsApi, 'myActivity').mockResolvedValue(emptyPage)
    render(<MemoryRouter><ToastProvider><MyActivities /></ToastProvider></MemoryRouter>)
    expect(screen.getByRole('heading', { name: 'My Activities' })).toBeInTheDocument()
    expect(await screen.findByText(/no matching events/i)).toBeInTheDocument()
    const actionOptions = Array.from(screen.getByLabelText('Action').options, (option) => option.textContent)
    expect(actionOptions).toContain('Deactivated user')
    expect(actionOptions).toContain('Reactivated user')
    expect(actionOptions).not.toContain('Expired-session request')
    expect(actionOptions).not.toContain('Updated profile')
    expect(actionOptions).not.toContain('Changed password')
    expect(actionOptions).not.toContain('Failed password change')
  })
})

describe('admin document audit navigation', () => {
  afterEach(() => vi.restoreAllMocks())

  it('links deleted document titles to their audit history', async () => {
    vi.spyOn(adminApi, 'documents').mockResolvedValue({
      items: [{
        id: 'doc-1',
        title: 'Board notes',
        owner: { full_name: 'Alice Owner', email: 'alice@example.com' },
        extension: 'pdf',
        size: 2048,
        version_number: 1,
        created_at: '2026-12-01T10:00:00Z',
        deleted: true,
        purged: true,
      }],
      meta: { page: 1, per_page: 15, total: 1, pages: 1 },
    })

    render(<MemoryRouter><ToastProvider><AdminDocuments /></ToastProvider></MemoryRouter>)

    const title = await screen.findByRole('link', { name: 'Board notes' })
    expect(title).toHaveAttribute('href', '/app/admin/documents/doc-1/audit')
    expect(screen.getByText('Permanently deleted')).toBeInTheDocument()
  })
})

describe('admin user management', () => {
  afterEach(() => vi.restoreAllMocks())

  it('keeps the admin role immutable and removes role-change controls', async () => {
    vi.spyOn(authService, 'me').mockResolvedValue({
      user: { id: 'admin-1', role: 'ADMIN' },
      session_expires_at: null,
    })
    vi.spyOn(adminApi, 'users').mockResolvedValue({
      items: [
        { id: 'user-1', full_name: 'Regular User', email: 'user@example.com', role: 'USER', is_active: true },
        { id: 'admin-1', full_name: 'Permanent Admin', email: 'admin@example.com', role: 'ADMIN', is_active: true },
      ],
      meta: { page: 1, per_page: 15, total: 2, pages: 1 },
    })

    render(<MemoryRouter><ToastProvider><AuthProvider><AdminUsers /></AuthProvider></ToastProvider></MemoryRouter>)

    const adminName = await screen.findByRole('link', { name: 'Permanent Admin' })
    expect(adminName).toHaveAttribute('href', '/app/admin/users/admin-1')
    expect(screen.queryByRole('button', { name: /make admin|make user/i })).not.toBeInTheDocument()
    expect(within(screen.getByText('admin@example.com').closest('tr')).queryByRole('button')).not.toBeInTheDocument()
    expect(within(screen.getByText('user@example.com').closest('tr')).getByRole('button', { name: 'Deactivate' })).toBeInTheDocument()
  })
})
