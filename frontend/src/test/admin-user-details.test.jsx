import { render, screen } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import AdminUserDetails from '../pages/admin/AdminUserDetails'
import { adminApi } from '../services/documents'

describe('admin user details', () => {
  afterEach(() => vi.restoreAllMocks())

  it('shows the selected user profile and their activity history', async () => {
    vi.spyOn(adminApi, 'user').mockResolvedValue({
      id: 'user-1',
      full_name: 'Casey Smith',
      email: 'casey@example.com',
      role: 'USER',
      is_active: false,
      created_at: '2026-12-01T10:00:00Z',
      last_login_at: null,
    })
    vi.spyOn(adminApi, 'userActivity').mockResolvedValue({
      items: [],
      meta: { page: 1, per_page: 15, total: 0, pages: 1 },
    })

    render(
      <MemoryRouter initialEntries={['/app/admin/users/user-1']}>
        <Routes>
          <Route path="/app/admin/users/:id" element={<AdminUserDetails />} />
        </Routes>
      </MemoryRouter>,
    )

    expect(await screen.findByRole('heading', { name: 'Casey Smith' })).toBeInTheDocument()
    expect(screen.getByText('casey@example.com')).toBeInTheDocument()
    expect(screen.getByText('Deactivated')).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'User activities' })).toBeInTheDocument()
    expect(await screen.findByText(/no matching events/i)).toBeInTheDocument()
    expect(adminApi.userActivity).toHaveBeenCalledWith('user-1', expect.objectContaining({ page: 1 }))
  })
})
