import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, expect, test, vi } from 'vitest'
import Dashboard from '../pages/Dashboard'
import { api } from '../services/api'

vi.mock('../services/api')

beforeEach(() => {
  vi.clearAllMocks()
})

test('renders gdp from api and dispatches tax action', async () => {
  const user = userEvent.setup()
  vi.mocked(api.getCountry).mockResolvedValue({
    id: 'US',
    name: 'United States',
    gdp_usd: 6.4e12,
    gdp_per_capita_usd: 19_000,
    population: 340_000_000,
    gov_budget_usd: 4e12,
    public_debt_usd: 2e13,
    inflation_pct: 2.1,
    unemployment_pct: 3.7,
    tax_rate_pct: 10,
    approval: 50,
    rd_share: 0.03,
  })
  vi.mocked(api.getSim).mockResolvedValue({ day: 0, paused: false })
  vi.mocked(api.postPolicy).mockResolvedValue({ applied: ['tax_rate_pct'] })

  render(<Dashboard id="US" />)

  await screen.findByText('6.4T')
  await user.click(screen.getByRole('button', { name: 'Raise tax' }))
  expect(api.postPolicy).toHaveBeenCalledWith('US', { action: 'set_tax_rate' })
})
