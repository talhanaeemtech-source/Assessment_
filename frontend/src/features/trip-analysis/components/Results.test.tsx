import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'

import { makeAnalysis, makeRoute } from '../test/fixtures'
import { AnalysisNotices } from './AnalysisNotices'
import { RecommendationBanner } from './RecommendationBanner'
import { RouteComparison } from './RouteComparison'

describe('RecommendationBanner', () => {
  it('names the recommended route and the reason', () => {
    const a = makeAnalysis()
    render(<RecommendationBanner recommendation={a.recommendation} routes={a.routes} />)
    expect(screen.getByText('Recommended: Route 1')).toBeVisible()
    expect(screen.getByText(/shortest travel time/)).toBeVisible()
  })

  it('lists cautions', () => {
    const a = makeAnalysis()
    const rec = {
      ...a.recommendation,
      status: 'recommended_with_caution' as const,
      cautions: ['Forecast coverage is incomplete: risk is Unknown for 25.0 mi.'],
    }
    render(<RecommendationBanner recommendation={rec} routes={a.routes} />)
    expect(screen.getByText('Recommended with caution: Route 1')).toBeVisible()
    expect(screen.getByText(/risk is Unknown for 25.0 mi/)).toBeVisible()
  })

  it('states clearly when no route is safe', () => {
    const a = makeAnalysis()
    const rec = {
      ...a.recommendation,
      status: 'no_safe_route' as const,
      route_id: null,
      reason: 'No safe route is available: every route crosses No Travel conditions.',
    }
    render(<RecommendationBanner recommendation={rec} routes={a.routes} />)
    expect(screen.getByRole('alert')).toHaveTextContent('No safe route available')
    expect(screen.queryByText(/^Recommended/)).not.toBeInTheDocument()
  })
})

describe('RouteComparison', () => {
  it('shows routes in rank order with distance, duration and risk miles', () => {
    render(<RouteComparison analysis={makeAnalysis()} selectedRouteId="route-1" onSelectRoute={() => {}} />)
    const cards = screen.getAllByRole('article')
    expect(cards.map((c) => c.getAttribute('aria-label'))).toEqual([
      'Route 1, rank 1',
      'Route 3, rank 2',
      'Route 2, rank 3',
    ])
    const first = within(cards[0]!)
    expect(first.getByText('Recommended')).toBeVisible()
    // distance (header) and Low miles (breakdown) both read 1,000 mi
    expect(first.getAllByText('1,000 mi')).toHaveLength(2)
    expect(first.getByText('20 h 07 min')).toBeVisible()
    expect(first.getByText('Primary route')).toBeVisible()
    expect(first.getByRole('button', { pressed: true })).toBeVisible()
  })

  it('marks No Travel routes as not eligible and shows their miles', () => {
    const analysis = makeAnalysis({
      routes: [makeRoute('route-1', 1), makeRoute('route-2', 2, { low: 900, no_travel: 100 })],
    })
    render(<RouteComparison analysis={analysis} selectedRouteId={null} onSelectRoute={() => {}} />)
    const card = screen.getByRole('article', { name: 'Route 2, rank 2' })
    expect(within(card).getByText('Not eligible: No Travel conditions')).toBeVisible()
    const breakdown = card.querySelector('dl') as HTMLElement
    expect(within(breakdown).getByText('No Travel').nextElementSibling).toHaveTextContent('100 mi')
  })

  it('makes incomplete forecast coverage visible on the card', () => {
    const analysis = makeAnalysis({ routes: [makeRoute('route-1', 1, { low: 975, unknown: 25 })] })
    render(<RouteComparison analysis={analysis} selectedRouteId={null} onSelectRoute={() => {}} />)
    expect(screen.getByText(/Forecast incomplete: 1 of 3 checkpoints lack full data \(25 mi of Unknown risk\)/)).toBeVisible()
    expect(screen.getByText('1 distinct route found (3 requested)')).toBeVisible()
  })

  it('reports selection', async () => {
    const onSelect = vi.fn()
    render(<RouteComparison analysis={makeAnalysis()} selectedRouteId="route-1" onSelectRoute={onSelect} />)
    await userEvent.click(within(screen.getByRole('article', { name: 'Route 2, rank 3' })).getByRole('button'))
    expect(onSelect).toHaveBeenCalledWith('route-2')
  })
})

describe('AnalysisNotices', () => {
  it('shows partial status and every warning', () => {
    const analysis = makeAnalysis({
      status: 'partial',
      warnings: ['The left-side alternative could not be routed.', 'Only 2 distinct routes could be found.'],
    })
    render(<AnalysisNotices analysis={analysis} />)
    expect(screen.getByText('Partial forecast')).toBeVisible()
    expect(screen.getByText('The left-side alternative could not be routed.')).toBeVisible()
    expect(screen.getByText('Only 2 distinct routes could be found.')).toBeVisible()
  })
})
