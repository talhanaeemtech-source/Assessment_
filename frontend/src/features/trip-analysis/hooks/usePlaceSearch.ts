import { keepPreviousData, useQuery } from '@tanstack/react-query'

import { searchPlaces } from '../api/trip-api'
import { useDebouncedValue } from './useDebouncedValue'

export const PLACE_SEARCH_MIN_CHARS = 3
export const PLACE_SEARCH_DEBOUNCE_MS = 300

/** Debounced autocomplete: at most one request per pause in typing (protects geocoding quota). */
export function usePlaceSearch(text: string) {
  const query = useDebouncedValue(text.trim(), PLACE_SEARCH_DEBOUNCE_MS)
  const enabled = query.length >= PLACE_SEARCH_MIN_CHARS
  return useQuery({
    queryKey: ['places', query],
    queryFn: ({ signal }) => searchPlaces(query, signal),
    enabled,
    staleTime: 5 * 60_000,
    placeholderData: keepPreviousData,
    retry: false,
  })
}
