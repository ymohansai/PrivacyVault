import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { ToastProvider } from '../components/Toast'
import ProtectedRoute from '../components/ProtectedRoute'
import { AuthProvider } from '../context/AuthContext'
import { Profile } from '../pages/Account'
import { authService } from '../services/auth'

const user = { id: 'user-1', full_name: 'Alice Example', email: 'alice@example.com', role: 'USER', is_active: true, theme: 'LIGHT', created_at: '2026-01-01T00:00:00Z' }
const profile = {
  ...user,
  phone_number: null,
  gender: null,
  location: null,
  date_of_birth: null,
  has_profile_picture: false,
}

function renderProfile() {
  return render(
    <MemoryRouter>
      <ToastProvider>
        <AuthProvider>
          <ProtectedRoute><Profile /></ProtectedRoute>
        </AuthProvider>
      </ToastProvider>
    </MemoryRouter>,
  )
}

describe('Profile settings', () => {
  afterEach(() => {
    vi.restoreAllMocks()
    document.documentElement.classList.remove('dark')
  })

  it('keeps account, personal, theme, and password controls in one profile card', async () => {
    vi.spyOn(authService, 'me').mockResolvedValue({ user, session_expires_at: null })
    vi.spyOn(authService, 'profile').mockResolvedValue(profile)

    renderProfile()

    expect(await screen.findByRole('heading', { name: 'Personal details', level: 2 })).toBeInTheDocument()
    expect(screen.getAllByRole('heading', { level: 2 })).toHaveLength(1)
    expect(screen.getByText('alice@example.com')).toBeInTheDocument()
    expect(screen.getByRole('switch', { name: 'Dark mode' })).toHaveAttribute('aria-checked', 'false')
    expect(screen.getByLabelText('Mobile number')).toHaveAttribute('placeholder', 'Enter mobile number')
    expect(screen.getByLabelText('Location')).toHaveAttribute('placeholder', 'Enter your location')
    expect(Array.from(screen.getByLabelText('Gender').options, (option) => option.value))
      .toEqual(['', 'male', 'female', 'prefer_not_to_say'])
    expect(screen.queryByRole('button', { name: 'Edit personal details' })).not.toBeInTheDocument()
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: 'Change password' }))
    expect(await screen.findByRole('dialog', { name: 'Change password' })).toBeInTheDocument()
  })

  it('edits only the optional personal profile fields', async () => {
    vi.spyOn(authService, 'me').mockResolvedValue({ user, session_expires_at: null })
    vi.spyOn(authService, 'profile').mockResolvedValue(profile)
    const update = vi.spyOn(authService, 'updateProfile').mockResolvedValue(profile)

    renderProfile()
    const saveButton = await screen.findByRole('button', { name: 'Save changes' })
    const resetButton = screen.getByRole('button', { name: 'Reset' })
    expect(saveButton).toBeDisabled()
    expect(resetButton).toBeDisabled()
    fireEvent.change(screen.getByLabelText('Mobile number'), { target: { value: '+1 555 234 5678' } })
    expect(saveButton).toBeEnabled()
    expect(resetButton).toBeEnabled()
    fireEvent.click(resetButton)
    expect(screen.getByLabelText('Mobile number')).toHaveValue('')
    expect(saveButton).toBeDisabled()

    fireEvent.change(screen.getByLabelText('Mobile number'), { target: { value: '+1 555 234 5678' } })
    fireEvent.change(screen.getByLabelText('Gender'), { target: { value: 'female' } })
    fireEvent.change(screen.getByLabelText('Location'), { target: { value: 'Seattle' } })
    fireEvent.change(screen.getByLabelText('Date of birth'), { target: { value: '1990-04-12' } })
    fireEvent.click(saveButton)

    await waitFor(() => expect(update).toHaveBeenCalledWith({
      phone_number: '+1 555 234 5678',
      gender: 'female',
      location: 'Seattle',
      date_of_birth: '1990-04-12',
    }))
    expect(update.mock.calls[0][0]).not.toHaveProperty('email')
    expect(update.mock.calls[0][0]).not.toHaveProperty('role')
  })

  it('requires the current password and submits only the current and new passwords', async () => {
    vi.spyOn(authService, 'me').mockResolvedValue({ user, session_expires_at: null })
    vi.spyOn(authService, 'profile').mockResolvedValue(profile)
    const changePassword = vi.spyOn(authService, 'changePassword').mockResolvedValue({ changed: true })

    renderProfile()
    fireEvent.click(await screen.findByRole('button', { name: 'Change password' }))
    fireEvent.change(await screen.findByLabelText('Current password'), { target: { value: 'OldPassword!123' } })
    fireEvent.change(screen.getByLabelText('New password'), { target: { value: 'NewPassword!456' } })
    fireEvent.change(screen.getByLabelText('Confirm new password'), { target: { value: 'NewPassword!456' } })
    fireEvent.click(screen.getAllByRole('button', { name: 'Change password' }).find((button) => button.type === 'submit'))

    await waitFor(() => expect(changePassword).toHaveBeenCalledWith({
      current_password: 'OldPassword!123',
      new_password: 'NewPassword!456',
    }))
  })

  it('saves the theme preference and applies dark mode from the account setting', async () => {
    vi.spyOn(authService, 'me')
      .mockResolvedValueOnce({ user, session_expires_at: null })
      .mockResolvedValueOnce({ user: { ...user, theme: 'DARK' }, session_expires_at: null })
    vi.spyOn(authService, 'profile').mockResolvedValue(profile)
    const update = vi.spyOn(authService, 'updateProfile').mockResolvedValue({ ...profile, theme: 'DARK' })

    renderProfile()
    fireEvent.click(await screen.findByRole('switch', { name: 'Dark mode' }))

    await waitFor(() => expect(update).toHaveBeenCalledWith({ theme: 'DARK' }))
    await waitFor(() => expect(document.documentElement).toHaveClass('dark'))
  })
})
