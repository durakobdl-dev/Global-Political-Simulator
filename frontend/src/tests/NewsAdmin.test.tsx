import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, test, vi } from 'vitest'
import { api } from '../services/api'
import NewsPage from '../pages/NewsPage'
import AdminPage from '../pages/AdminPage'

vi.mock('../services/api')

beforeEach(() => {
  vi.clearAllMocks()
  vi.mocked(api.latestNews).mockResolvedValue([
    {
      id: 'n1',
      day: 1,
      category: 'economy',
      country_id: 'US',
      event_type: 'tax_change',
      title: 'Tech giant shares rally',
      body: 'Markets reacted',
      event_id: 'e1',
    },
  ])
  vi.mocked(api.postAdmin).mockResolvedValue({ paused: true } as never)
})

describe('news feed and admin panel', () => {
  test('news page lists headlines', async () => {
    render(<NewsPage />)
    expect(await screen.findByText('Tech giant shares rally')).toBeInTheDocument()
    expect(api.latestNews).toHaveBeenCalled()
  })

  test('admin pause posts to api', async () => {
    const user = userEvent.setup()
    render(<AdminPage />)
    await user.click(screen.getByRole('button', { name: 'Pause' }))
    // Third arg is the admin key (empty string from localStorage default)
    expect(api.postAdmin).toHaveBeenCalledWith('/simulation/pause', undefined, '')
  })
})
