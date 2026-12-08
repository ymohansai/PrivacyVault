import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import AccessPreview from '../components/AccessPreview'
import FeatureCarousel, { SLIDES } from '../components/FeatureCarousel'
import Landing from '../pages/Landing'
import { AuthProvider } from '../context/AuthContext'

vi.mock('../services/auth', () => ({
  authService: { me: vi.fn().mockRejectedValue(new Error('401')), login: vi.fn(), logout: vi.fn(), register: vi.fn() },
}))

describe('FeatureCarousel', () => {
  it('renders exactly four feature slides, each with a heading and benefits', () => {
    render(<FeatureCarousel />)
    expect(SLIDES).toHaveLength(4)
    const slides = screen.getAllByRole('group')
    expect(slides).toHaveLength(4)
    slides.forEach((s) => {
      expect(within(s).getByRole('heading', { level: 3 })).toBeInTheDocument()
      expect(within(s).getAllByRole('listitem').length).toBeGreaterThanOrEqual(3)
    })
  })

  it('has next/previous controls and one dot per slide', async () => {
    render(<FeatureCarousel />)
    expect(screen.getByRole('button', { name: /previous feature/i })).toBeDisabled()
    expect(screen.getByRole('button', { name: /next feature/i })).toBeEnabled()
    expect(screen.getAllByRole('tab')).toHaveLength(4)
    expect(screen.getByText(/feature 1 of 4/i)).toBeInTheDocument()
  })
})

describe('AccessPreview', () => {
  it('revokes a recipient and shows the 403 the next request would get', async () => {
    const user = userEvent.setup()
    render(<AccessPreview />)
    expect(screen.getByText(/shared with 3 people/i)).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: /revoke access for devon park/i }))
    expect(screen.getByText(/shared with 2 people/i)).toBeInTheDocument()
    expect(screen.getByText(/403 forbidden/i)).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: /reset sample/i }))
    expect(screen.getByText(/shared with 3 people/i)).toBeInTheDocument()
  })
})

describe('Landing page', () => {
  it('contains every scroll section and the permission matrix', () => {
    render(<MemoryRouter><AuthProvider><Landing /></AuthProvider></MemoryRouter>)
    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent(/share sensitive documents/i)
    for (const id of ['features', 'how', 'permissions', 'security']) {
      expect(document.getElementById(id)).not.toBeNull()
    }
    expect(screen.getByRole('table')).toBeInTheDocument()
    expect(screen.getAllByRole('link', { name: /create (your )?account/i }).length).toBeGreaterThan(0)
  })
})
