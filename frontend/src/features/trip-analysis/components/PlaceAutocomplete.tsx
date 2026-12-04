import { Loader2, MapPin } from 'lucide-react'
import { useId, useState, type KeyboardEvent } from 'react'

import { Field } from '@/components/ui/field'
import { describedBy, inputClass } from '@/components/ui/field-utils'
import { cn } from '@/lib/utils'

import { PLACE_SEARCH_MIN_CHARS, usePlaceSearch } from '../hooks/usePlaceSearch'
import type { Place } from '../types'

interface PlaceAutocompleteProps {
  id: string
  label: string
  placeholder: string
  value: Place | null
  onChange: (place: Place | null) => void
  onBlur?: () => void
  error?: string
}

/**
 * ARIA 1.2 combobox: free-text input with a listbox of geocoded places. A value is only
 * accepted when picked from the list, so the backend always receives real coordinates.
 */
export function PlaceAutocomplete({
  id,
  label,
  placeholder,
  value,
  onChange,
  onBlur,
  error,
}: PlaceAutocompleteProps) {
  const listId = useId()
  const [text, setText] = useState(value?.label ?? '')
  const [open, setOpen] = useState(false)
  const [active, setActive] = useState(0)
  const searchText = value && text === value.label ? '' : text
  const { data: results = [], isFetching, isError, error: searchError } = usePlaceSearch(searchText)
  const showList = open && searchText.trim().length >= PLACE_SEARCH_MIN_CHARS

  function select(place: Place) {
    onChange(place)
    setText(place.label)
    setOpen(false)
  }

  function onKeyDown(event: KeyboardEvent<HTMLInputElement>) {
    if (event.key === 'ArrowDown') {
      event.preventDefault()
      setOpen(true)
      setActive((i) => Math.min(i + 1, Math.max(results.length - 1, 0)))
    } else if (event.key === 'ArrowUp') {
      event.preventDefault()
      setActive((i) => Math.max(i - 1, 0))
    } else if (event.key === 'Enter' && showList && results[active]) {
      event.preventDefault()
      select(results[active])
    } else if (event.key === 'Escape') {
      setOpen(false)
    }
  }

  const hint = value ? undefined : `Type at least ${PLACE_SEARCH_MIN_CHARS} characters and pick a result.`

  return (
    <Field id={id} label={label} error={error} hint={hint}>
      <div className="relative">
        <MapPin aria-hidden className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-slate-400" />
        <input
          id={id}
          type="text"
          role="combobox"
          autoComplete="off"
          aria-autocomplete="list"
          aria-expanded={showList}
          aria-controls={listId}
          aria-activedescendant={showList && results[active] ? `${listId}-${active}` : undefined}
          aria-invalid={Boolean(error)}
          aria-describedby={describedBy(id, error, Boolean(hint))}
          placeholder={placeholder}
          className={cn(inputClass, 'pl-9')}
          value={text}
          onChange={(event) => {
            setText(event.target.value)
            setActive(0)
            setOpen(true)
            if (value) onChange(null)
          }}
          onFocus={() => setOpen(true)}
          onBlur={() => {
            // Delay so a click on an option registers before the list closes.
            setTimeout(() => setOpen(false), 150)
            onBlur?.()
          }}
          onKeyDown={onKeyDown}
        />
        {isFetching && (
          <Loader2 aria-label="Searching" className="absolute top-1/2 right-3 size-4 -translate-y-1/2 animate-spin text-slate-400" />
        )}
        {showList && (
          <ul
            id={listId}
            role="listbox"
            aria-label={`${label} suggestions`}
            className="absolute z-[1000] mt-1 max-h-64 w-full overflow-auto rounded-md border border-slate-200 bg-white py-1 text-sm shadow-lg"
          >
            {isError && (
              <li className="px-3 py-2 text-red-700" role="presentation">
                {searchError instanceof Error ? searchError.message : 'Place search failed.'}
              </li>
            )}
            {!isError && !isFetching && results.length === 0 && (
              <li className="px-3 py-2 text-slate-500" role="presentation">
                No matching places.
              </li>
            )}
            {results.map((place, index) => (
              <li
                key={`${place.label}-${place.lat}-${place.lon}`}
                id={`${listId}-${index}`}
                role="option"
                aria-selected={index === active}
                className={cn(
                  'cursor-pointer px-3 py-2',
                  index === active ? 'bg-slate-100' : 'hover:bg-slate-50',
                )}
                onMouseDown={(event) => event.preventDefault()}
                onClick={() => select(place)}
              >
                {place.label}
              </li>
            ))}
          </ul>
        )}
      </div>
    </Field>
  )
}
