import { fireEvent, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'

import { makeRoute } from '../test/fixtures'
import { CheckpointDetails } from './CheckpointDetails'
import { CheckpointTable } from './CheckpointTable'
import { ForecastSlider } from './ForecastSlider'
import { RiskLegend } from './RiskLegend'

describe('ForecastSlider', () => {
  it('spans 0–48 h after departure and labels the selected hour', () => {
    const onChange = vi.fn()
    render(<ForecastSlider maxHours={48} startTime="2026-12-06T14:00:00Z" value={6} onChange={onChange} />)
    const slider = screen.getByRole('slider', { name: /heatmap forecast hour/i })
    expect(slider).toHaveAttribute('min', '0')
    expect(slider).toHaveAttribute('max', '48')
    // 14:00Z + 6 h = 20:00Z = 2:00 PM CST (tests run in America/Chicago)
    expect(slider).toHaveAttribute('aria-valuetext', expect.stringMatching(/Departure \+ 6 h · .*2:00 PM CST/))
    fireEvent.change(slider, { target: { value: '30' } })
    expect(onChange).toHaveBeenCalledWith(30)
  })
})

describe('CheckpointDetails', () => {
  it('shows distance, ETA, weather and per-hazard risk', () => {
    const route = makeRoute('route-1', 1, { low: 900, severe: 100 })
    const cp = route.checkpoints[1]!
    render(<CheckpointDetails checkpoint={cp} routeLabel={route.label} routeMiles={route.distance_miles} />)
    expect(screen.getByText('Checkpoint 1')).toBeVisible()
    expect(screen.getByText(/mile 25 of 1,000 mi/)).toBeVisible()
    expect(screen.getByText('8 mph (gusts 15 mph)')).toBeVisible()
    expect(screen.getAllByText('0.00 in/h')).toHaveLength(2)
    expect(screen.getByText(/driven by wind/)).toBeVisible()
  })

  it('shows missing weather as No data and Unknown, not zero or Low', () => {
    const route = makeRoute('route-1', 1, { low: 900, unknown: 100 })
    const cp = route.checkpoints[2]!
    render(<CheckpointDetails checkpoint={cp} routeLabel={route.label} routeMiles={route.distance_miles} />)
    expect(screen.getAllByText('No data').length).toBeGreaterThanOrEqual(3)
    expect(screen.getAllByText('Unknown').length).toBeGreaterThanOrEqual(1)
    expect(screen.getByText(/Forecast data incomplete/)).toBeVisible()
  })

  it('explains an applied load rule', () => {
    const route = makeRoute('route-1', 1)
    const base = route.checkpoints[1]!
    const cp = {
      ...base,
      risk: { ...base.risk, wind: 'no_travel' as const, wind_before_load_rules: 'severe' as const, overall: 'no_travel' as const, load_rule_applied: 'LR-2' },
    }
    render(<CheckpointDetails checkpoint={cp} routeLabel={route.label} routeMiles={route.distance_miles} />)
    expect(screen.getByText('LR-2: Severe → No Travel for this load')).toBeVisible()
  })
})

describe('CheckpointTable', () => {
  it('lists checkpoints with a level breakdown and focuses one on the map', async () => {
    const route = makeRoute('route-1', 1, { low: 900, unknown: 100 })
    const onShow = vi.fn()
    render(<CheckpointTable route={route} onShowOnMap={onShow} />)
    expect(screen.getByText('2 Low · 1 Unknown')).toBeVisible()
    await userEvent.click(screen.getByText(/Checkpoint details/))
    const table = screen.getByRole('table')
    expect(within(table).getAllByRole('row')).toHaveLength(4)
    await userEvent.click(screen.getByRole('button', { name: 'Show Checkpoint 2 on the map' }))
    expect(onShow).toHaveBeenCalledWith(2)
  })
})

describe('RiskLegend', () => {
  it('labels every level and marks Unknown as no data', () => {
    render(<RiskLegend showHeatmap />)
    const legend = screen.getByRole('group', { name: 'Map legend' })
    for (const label of ['Low', 'Moderate', 'High', 'Severe', 'No Travel']) {
      expect(within(legend).getByText(label)).toBeVisible()
    }
    expect(within(legend).getByText('Unknown (no data, not safe)')).toBeVisible()
    expect(within(legend).getByText(/corridor heatmap for the hour on the slider/)).toBeVisible()
  })
})
