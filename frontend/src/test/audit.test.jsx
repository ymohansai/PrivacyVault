import { render, screen } from '@testing-library/react'
import AuditTable from '../components/AuditTable'

describe('AuditTable share recipient details', () => {
  it('shows the recipient name and email instead of their UUID', async () => {
    const recipientId = 'd014cf6d-e2ef-41ba-9259-90d0d73699c2'
    const fetcher = async () => ({
      items: [{
        id: 'event-1',
        action: 'DOCUMENT_SHARE',
        status: 'SUCCESS',
        created_at: '2026-12-06T14:32:00Z',
        actor: { full_name: 'Owner', email: 'owner@example.com' },
        metadata: {
          permission: 'VIEW',
          recipient: recipientId,
          recipient_name: 'Bob Viewer',
          recipient_email: 'bob@example.com',
        },
        integrity: 'valid',
      }],
      meta: { page: 1, pages: 1, total: 1 },
    })

    render(<AuditTable fetcher={fetcher} showDocument={false} actions={['DOCUMENT_SHARE']} />)

    expect(await screen.findByText('Bob Viewer')).toBeInTheDocument()
    expect(screen.getByText('bob@example.com')).toBeInTheDocument()
    expect(screen.queryByText(recipientId)).not.toBeInTheDocument()
  })
})

describe('AuditTable file size details', () => {
  it('displays the file size using readable units instead of bytes', async () => {
    const fetcher = async () => ({
      items: [{
        id: 'event-2',
        action: 'DOCUMENT_UPLOAD',
        status: 'SUCCESS',
        created_at: '2026-12-06T14:32:00Z',
        actor: { full_name: 'Owner', email: 'owner@example.com' },
        metadata: { filename: 'report.docx', size: 17382 },
        integrity: 'valid',
      }],
      meta: { page: 1, pages: 1, total: 1 },
    })

    render(<AuditTable fetcher={fetcher} showDocument={false} actions={['DOCUMENT_UPLOAD']} />)

    expect(await screen.findByText('17.0 KB')).toBeInTheDocument()
    expect(screen.queryByText('17382')).not.toBeInTheDocument()
  })
})

describe('AuditTable admin user updates', () => {
  it('shows a clear status action and user identity instead of JSON and UUIDs', async () => {
    const fetcher = async () => ({
      items: [{
        id: 'event-3',
        action: 'ADMIN_USER_UPDATE',
        status: 'SUCCESS',
        created_at: '2026-12-06T14:32:00Z',
        actor: { full_name: 'Administrator', email: 'admin@example.com' },
        metadata: {
          user_name: 'Casey User',
          user_email: 'casey@example.com',
          account_status: 'Deactivated',
        },
        integrity: 'valid',
      }, {
        id: 'event-4',
        action: 'ADMIN_USER_UPDATE',
        status: 'SUCCESS',
        created_at: '2026-12-06T14:31:00Z',
        actor: { full_name: 'Administrator', email: 'admin@example.com' },
        metadata: {
          user_name: 'Jordan User',
          user_email: 'jordan@example.com',
          account_status: 'Reactivated',
        },
        integrity: 'valid',
      }],
      meta: { page: 1, pages: 1, total: 1 },
    })

    render(<AuditTable fetcher={fetcher} showDocument={false} actions={['ADMIN_USER_DEACTIVATED', 'ADMIN_USER_REACTIVATED']} />)

    expect(await screen.findByText('Deactivated user')).toBeInTheDocument()
    expect(screen.getByRole('row', { name: /Reactivated user/ })).toBeInTheDocument()
    expect(screen.getByText('Casey User')).toBeInTheDocument()
    expect(screen.getByText('casey@example.com')).toBeInTheDocument()
    expect(screen.getByText('Deactivated', { selector: 'dd' })).toBeInTheDocument()
    expect(screen.queryByText('Admin changed a user')).not.toBeInTheDocument()
    const actionOptions = Array.from(screen.getByLabelText('Action').options, (option) => option.textContent)
    expect(actionOptions).toContain('Deactivated user')
    expect(actionOptions).toContain('Reactivated user')
    expect(actionOptions).not.toContain('User account updated')
  })
})
