import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { AuthProvider } from '../context/AuthContext'
import Login from '../pages/Login'
import Register from '../pages/Register'
import { authService } from '../services/auth'

vi.mock('../services/auth', () => ({
  authService: { me: vi.fn(), login: vi.fn(), logout: vi.fn(), register: vi.fn() },
}))

const renderAt = (path) => render(
  <MemoryRouter initialEntries={[path]}>
    <AuthProvider>
      <Routes>
        <Route path="/login" element={<Login />} />
        <Route path="/register" element={<Register />} />
        <Route path="/app" element={<p>dashboard</p>} />
      </Routes>
    </AuthProvider>
  </MemoryRouter>,
)

beforeEach(() => { vi.clearAllMocks(); authService.me.mockRejectedValue(new Error('401')) })

describe('Login', () => {
  it('shows validation errors and does not call the API when empty', async () => {
    const user = userEvent.setup()
    renderAt('/login')
    await user.click(await screen.findByRole('button', { name: /^sign in$/i }))
    expect(await screen.findByText(/enter your email address/i)).toBeInTheDocument()
    expect(authService.login).not.toHaveBeenCalled()
  })

  it('shows the server error for wrong credentials', async () => {
    authService.login.mockRejectedValue({ response: { status: 401, data: { error: { code: 'INVALID_CREDENTIALS', message: 'Email or password is incorrect.' } } } })
    const user = userEvent.setup()
    renderAt('/login')
    await user.type(await screen.findByLabelText(/email/i), 'amelia.reed@example.com')
    await user.type(screen.getByLabelText(/password/i), 'wrong')
    await user.click(screen.getByRole('button', { name: /^sign in$/i }))
    expect(await screen.findByRole('alert')).toHaveTextContent(/incorrect/i)
  })

  it('never writes anything to localStorage or sessionStorage', async () => {
    const user = userEvent.setup()
    renderAt('/login')
    await user.type(await screen.findByLabelText(/email/i), 'a@example.com')
    expect(localStorage.length).toBe(0)
    expect(sessionStorage.length).toBe(0)
  })
})

describe('Register', () => {
  it('shows live password requirements and blocks a weak password', async () => {
    const user = userEvent.setup()
    renderAt('/register')
    await user.type(await screen.findByLabelText(/full name/i), 'Amelia Reed')
    await user.type(screen.getByLabelText(/^email/i), 'amelia.reed@example.com')
    await user.type(screen.getByLabelText(/^password$/i), 'weak')
    await user.type(screen.getByLabelText(/confirm password/i), 'weak')
    await user.click(screen.getByRole('button', { name: /create account/i }))
    expect(await screen.findByText(/does not meet all the requirements/i)).toBeInTheDocument()
    expect(authService.register).not.toHaveBeenCalled()
  })

  it('submits a valid form without sending the confirmation field', async () => {
    authService.register.mockResolvedValue({})
    const user = userEvent.setup()
    renderAt('/register')
    await user.type(await screen.findByLabelText(/full name/i), 'Amelia Reed')
    await user.type(screen.getByLabelText(/^email/i), 'amelia.reed@example.com')
    await user.type(screen.getByLabelText(/^password$/i), 'Str0ng!Passphrase-42')
    await user.type(screen.getByLabelText(/confirm password/i), 'Str0ng!Passphrase-42')
    await user.click(screen.getByRole('button', { name: /create account/i }))
    await waitFor(() => expect(authService.register).toHaveBeenCalledWith({
      full_name: 'Amelia Reed', email: 'amelia.reed@example.com', password: 'Str0ng!Passphrase-42',
    }))
  })

  it('maps a duplicate-email server error onto the email field', async () => {
    authService.register.mockRejectedValue({ response: { status: 409, data: { error: { code: 'EMAIL_EXISTS', message: 'An account with this email already exists.' } } } })
    const user = userEvent.setup()
    renderAt('/register')
    await user.type(await screen.findByLabelText(/full name/i), 'Amelia Reed')
    await user.type(screen.getByLabelText(/^email/i), 'amelia.reed@example.com')
    await user.type(screen.getByLabelText(/^password$/i), 'Str0ng!Passphrase-42')
    await user.type(screen.getByLabelText(/confirm password/i), 'Str0ng!Passphrase-42')
    await user.click(screen.getByRole('button', { name: /create account/i }))
    expect(await screen.findByText(/already exists/i)).toBeInTheDocument()
  })
})
