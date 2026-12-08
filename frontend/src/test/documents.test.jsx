import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { useState } from 'react'
import Modal, { ConfirmDialog } from '../components/Modal'
import { ToastProvider } from '../components/Toast'
import { DeleteDocumentDialog } from '../components/DocumentDialogs'
import DocumentDetails from '../pages/DocumentDetails'
import DocumentPreview from '../pages/DocumentPreview'
import api from '../services/api'
import { documentsApi } from '../services/documents'
import { formatBytes, shortHash } from '../utils/format'

vi.mock('pdfjs-dist', () => ({
  GlobalWorkerOptions: {},
  getDocument: vi.fn(() => ({
    promise: Promise.resolve({
      numPages: 1,
      getPage: vi.fn(async () => ({
        getViewport: () => ({ width: 100, height: 100 }),
        render: () => ({ promise: Promise.resolve(), cancel: vi.fn() }),
      })),
    }),
    destroy: vi.fn(),
  })),
}))

describe('upload requests', () => {
  it('send multipart FormData (axios would turn FormData into JSON under the JSON default header)', async () => {
    const post = vi.spyOn(api, 'post').mockResolvedValue({ data: { data: { id: 'x' } } })
    const put = vi.spyOn(api, 'put').mockResolvedValue({ data: { data: {} } })
    const file = new File(['%PDF-1.4'], 'a.pdf', { type: 'application/pdf' })
    await documentsApi.upload(file, 'Title', '')
    await documentsApi.replace('abc', file)
    for (const call of [post.mock.calls[0], put.mock.calls[0]]) {
      expect(call[1]).toBeInstanceOf(FormData)
      expect(call.at(-1).headers['Content-Type']).toBe('multipart/form-data')
    }
    expect(post.mock.calls[0][1].get('file').name).toBe('a.pdf')
    expect(post.mock.calls[0][1].has('description')).toBe(false)
  })

  it('sends the password in the authenticated delete request body', async () => {
    const remove = vi.spyOn(api, 'delete').mockResolvedValue({ data: { data: { deleted: true } } })
    await documentsApi.remove('doc-1', 'current-password')
    expect(remove).toHaveBeenCalledWith('/documents/doc-1', { data: { password: 'current-password' } })
  })
})

describe('Modal', () => {
  function Harness() {
    const [open, setOpen] = useState(false)
    return (<><button onClick={() => setOpen(true)}>open</button><Modal open={open} onClose={() => setOpen(false)} title="Share document"><input aria-label="email" /></Modal></>)
  }
  it('is a labelled dialog, closes on Escape and returns focus to the opener', async () => {
    const user = userEvent.setup()
    render(<Harness />)
    const opener = screen.getByRole('button', { name: 'open' })
    await user.click(opener)
    const dialog = await screen.findByRole('dialog', { name: 'Share document' })
    expect(dialog).toHaveAttribute('aria-modal', 'true')
    await user.keyboard('{Escape}')
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(opener).toHaveFocus()
  })

  it('ConfirmDialog calls onConfirm and offers Cancel', async () => {
    const user = userEvent.setup(); const onConfirm = vi.fn(); const onClose = vi.fn()
    render(<ConfirmDialog open onClose={onClose} onConfirm={onConfirm} title="Delete?" confirmLabel="Delete" danger><p>sure</p></ConfirmDialog>)
    await user.click(screen.getByRole('button', { name: 'Delete' })); expect(onConfirm).toHaveBeenCalled()
    await user.click(screen.getByRole('button', { name: 'Cancel' })); expect(onClose).toHaveBeenCalled()
  })
})

describe('DeleteDocumentDialog', () => {
  it('requires the current password and sends it with the delete request', async () => {
    const user = userEvent.setup()
    const remove = vi.spyOn(documentsApi, 'remove').mockResolvedValue({})
    const onDone = vi.fn()
    render(<DeleteDocumentDialog open onClose={vi.fn()} doc={{ id: 'd1', title: 'Board notes' }} onDone={onDone} />)

    const submit = screen.getByRole('button', { name: /move to trash/i })
    expect(submit).toBeDisabled()
    await user.type(screen.getByLabelText('Confirm your password'), 'correct password')
    await user.click(submit)

    await waitFor(() => expect(remove).toHaveBeenCalledWith('d1', 'correct password'))
    expect(onDone).toHaveBeenCalled()
    expect(screen.getByText(/restore it from my documents for 7 days/i)).toBeInTheDocument()
  })
})

describe('DocumentDetails for a recipient', () => {
  const base = { id: 'd1', title: 'Board notes', description: null, owner: { id: 'o', full_name: 'Alice Owner', email: 'alice@example.com' },
    created_at: '2030-01-01T00:00:00Z', updated_at: '2030-01-01T00:00:00Z',
    current_version: { id: 'v1', version_number: 1, filename: 'notes.pdf', extension: 'pdf', mime_type: 'application/pdf', size: 2048, previewable: true } }
  const renderPage = () => render(<MemoryRouter initialEntries={['/app/documents/d1']}><ToastProvider><Routes><Route path="/app/documents/:id" element={<DocumentDetails />} /></Routes></ToastProvider></MemoryRouter>)

  beforeEach(() => { vi.restoreAllMocks(); vi.spyOn(documentsApi, 'integrity').mockResolvedValue({ status: 'verified' }) })

  it('VIEW: preview only, no download and no owner controls', async () => {
    vi.spyOn(documentsApi, 'get').mockResolvedValue({ ...base, role: 'VIEW' })
    renderPage()
    expect(await screen.findByText('Your access')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: /preview/i })).toBeInTheDocument()
    for (const name of [/download/i, /replace document/i, /edit details/i, /delete document/i, /^share$/i, /version history/i]) {
      expect(screen.queryByRole('button', { name })).not.toBeInTheDocument()
      expect(screen.queryByRole('link', { name })).not.toBeInTheDocument()
    }
    expect(screen.getByText(/downloading is not allowed/i)).toBeInTheDocument()
  })

  it('DOWNLOAD: gets a download button but still no owner controls', async () => {
    vi.spyOn(documentsApi, 'get').mockResolvedValue({ ...base, role: 'DOWNLOAD' })
    renderPage()
    expect(await screen.findByRole('button', { name: /download/i })).toBeInTheDocument()
    expect(screen.queryByText(/delete document/i)).not.toBeInTheDocument()
  })

  it('OWNER: sees management actions, checksum and people with access', async () => {
    vi.spyOn(documentsApi, 'get').mockResolvedValue({ ...base, role: 'OWNER', version_count: 2, permissions: [],
      current_version: { ...base.current_version, sha256: 'a'.repeat(64) } })
    renderPage()
    expect(await screen.findByText(/delete document/i)).toBeInTheDocument()
    expect(screen.getByText('a'.repeat(64))).toBeInTheDocument()
    expect(screen.getByText(/only you can see this document/i)).toBeInTheDocument()
  })

  it('shows an access-denied state for a 403', async () => {
    vi.spyOn(documentsApi, 'get').mockRejectedValue({ response: { status: 403, data: { error: { code: 'FORBIDDEN', message: 'no' } } } })
    renderPage()
    expect(await screen.findByRole('alert')).toHaveTextContent(/do not have access/i)
  })
})

describe('DocumentPreview for a recipient', () => {
  const base = { id: 'd1', title: 'Board notes', current_version: { filename: 'notes.pdf' } }
  const originalCreateObjectURL = Object.getOwnPropertyDescriptor(URL, 'createObjectURL')
  const renderPage = () => render(<MemoryRouter initialEntries={['/app/documents/d1/preview']}><ToastProvider><Routes><Route path="/app/documents/:id/preview" element={<DocumentPreview />} /></Routes></ToastProvider></MemoryRouter>)

  beforeEach(() => {
    vi.restoreAllMocks()
    Object.defineProperty(URL, 'createObjectURL', { configurable: true, value: vi.fn(() => 'blob:preview') })
    vi.spyOn(documentsApi, 'view').mockResolvedValue({ data: new Blob(['pdf'], { type: 'application/pdf' }) })
  })

  afterEach(() => {
    if (originalCreateObjectURL) Object.defineProperty(URL, 'createObjectURL', originalCreateObjectURL)
    else delete URL.createObjectURL
  })

  it('renders VIEW PDFs without a browser PDF viewer or save context menu', async () => {
    vi.spyOn(documentsApi, 'get').mockResolvedValue({ ...base, role: 'VIEW' })
    renderPage()
    const preview = await screen.findByRole('region', { name: 'PDF preview' })
    expect(await screen.findByLabelText('Page 1')).toBeInTheDocument()
    expect(preview.querySelector('iframe')).not.toBeInTheDocument()
    expect(fireEvent.contextMenu(screen.getByLabelText('Page 1').parentElement)).toBe(false)
    expect(screen.queryByRole('button', { name: /download/i })).not.toBeInTheDocument()
  })

  it('keeps the PDF toolbar and app download action for DOWNLOAD permission', async () => {
    vi.spyOn(documentsApi, 'get').mockResolvedValue({ ...base, role: 'DOWNLOAD' })
    renderPage()
    expect(await screen.findByTitle('Document preview')).toHaveAttribute('src', 'blob:preview')
    expect(screen.getByRole('button', { name: /download/i })).toBeInTheDocument()
  })
})

describe('format helpers', () => {
  it('formats sizes and hashes', () => {
    expect(formatBytes(512)).toBe('512 B'); expect(formatBytes(2048)).toBe('2.0 KB'); expect(formatBytes(5 * 1024 * 1024)).toBe('5.0 MB')
    expect(shortHash('a'.repeat(64))).toBe('aaaaaaaa…aaaaaa')
  })
})
