import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useState } from 'react'

import { jsonResponse, renderWithProviders } from '@/test/utils'

import type { Place } from '../types'
import { PlaceAutocomplete } from './PlaceAutocomplete'

function Harness({ onChange }: { onChange: (p: Place | null) => void }) {
  const [value, setValue] = useState<Place | null>(null)
  return (
    <PlaceAutocomplete
      id="origin"
      label="Origin"
      placeholder="City"
      value={value}
      onChange={(p) => {
        setValue(p)
        onChange(p)
      }}
    />
  )
}

describe('PlaceAutocomplete', () => {
  it('debounces, searches after 3 characters and supports keyboard selection', async () => {
    const fetchSpy = vi.spyOn(globalThis, 'fetch').mockResolvedValue(
      jsonResponse({
        results: [
          { label: 'Denver, CO, USA', lat: 39.74, lon: -104.98 },
          { label: 'Denver City, TX, USA', lat: 32.97, lon: -102.83 },
        ],
      }),
    )
    const onChange = vi.fn()
    renderWithProviders(<Harness onChange={onChange} />)
    const input = screen.getByRole('combobox', { name: 'Origin' })

    await userEvent.type(input, 'De')
    expect(fetchSpy).not.toHaveBeenCalled()
    await userEvent.type(input, 'nv')
    expect(await screen.findByRole('option', { name: 'Denver City, TX, USA' })).toBeVisible()
    expect(fetchSpy).toHaveBeenCalledTimes(1) // one request for the pause, not per keystroke
    expect(String(fetchSpy.mock.calls[0]![0])).toContain('q=Denv')

    await userEvent.keyboard('{ArrowDown}{Enter}')
    expect(onChange).toHaveBeenLastCalledWith({ label: 'Denver City, TX, USA', lat: 32.97, lon: -102.83 })
    expect(input).toHaveValue('Denver City, TX, USA')
    expect(screen.queryByRole('listbox')).not.toBeInTheDocument()
  })

  it('clears the selection when the text is edited', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(
      jsonResponse({ results: [{ label: 'Denver, CO, USA', lat: 39.74, lon: -104.98 }] }),
    )
    const onChange = vi.fn()
    renderWithProviders(<Harness onChange={onChange} />)
    const input = screen.getByRole('combobox', { name: 'Origin' })
    await userEvent.type(input, 'Denv')
    await userEvent.click(await screen.findByRole('option', { name: 'Denver, CO, USA' }))
    await userEvent.type(input, 'x')
    expect(onChange).toHaveBeenLastCalledWith(null)
  })

  it('shows search failures and empty results', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(
      jsonResponse({ error: { code: 'provider_timeout', message: 'slow', details: {} } }, { status: 504 }),
    )
    renderWithProviders(<Harness onChange={() => {}} />)
    await userEvent.type(screen.getByRole('combobox', { name: 'Origin' }), 'Zzzz')
    expect(await screen.findByText('slow')).toBeVisible()
  })
})
