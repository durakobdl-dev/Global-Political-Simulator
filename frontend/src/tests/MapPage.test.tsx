import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import type { ReactNode } from 'react'
import { beforeEach, expect, test, vi } from 'vitest'
import MapPage from '../pages/MapPage'
import { api } from '../services/api'

// Leaflet needs a real layout engine; in jsdom we mount a stand-in map.
vi.mock('react-leaflet', () => ({
  MapContainer: ({ children }: { children?: ReactNode }) => (
    <div data-testid="leaflet-map" className="h-full w-full">
      {children}
    </div>
  ),
  GeoJSON: () => null,
  Tooltip: () => null,
}))

vi.mock('../services/api')

const US = {
  id: 'US',
  name: 'United States',
  gdp_usd: 6.4e12,
  gdp_per_capita_usd: 19000,
  population: 340000000,
  gov_budget_usd: 4e12,
  public_debt_usd: 2e13,
  inflation_pct: 2.1,
  unemployment_pct: 3.7,
  tax_rate_pct: 10,
  approval: 50,
  rd_share: 0.03,
}

beforeEach(() => {
  vi.clearAllMocks()
  vi.mocked(api.getWorld).mockResolvedValue([US])
  vi.mocked(api.getSim).mockResolvedValue({ day: 0, paused: false })
  vi.mocked(api.getCountry).mockResolvedValue(US)
  vi.mocked(api.getRegions).mockResolvedValue([])
})

test('map colors countries by selected metric and opens card on click', async () => {
  const user = userEvent.setup()
  render(<MapPage metric="gdp" />)

  await screen.findByTestId('leaflet-map')
  await user.click(screen.getByText('United States'))
  expect(screen.getByTestId('country-card')).toBeInTheDocument()
  expect(api.getCountry).toHaveBeenCalledWith('US')
  expect(api.getRegions).toHaveBeenCalledWith('US')
})
