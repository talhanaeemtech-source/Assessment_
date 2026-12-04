import { zodResolver } from '@hookform/resolvers/zod'
import { Loader2, Route as RouteIcon } from 'lucide-react'
import { useEffect, useMemo } from 'react'
import { Controller, useForm } from 'react-hook-form'

import { Button } from '@/components/ui/button'
import { Field } from '@/components/ui/field'
import { describedBy, inputClass } from '@/components/ui/field-utils'
import { cn } from '@/lib/utils'

import {
  CHECKPOINT_INTERVALS,
  createTripFormSchema,
  DEFAULT_INTERVAL,
  MAX_LOAD_WEIGHT_LB,
  type TripFormValues,
} from '../schemas/trip-form'
import type { AnalyzeTripRequest } from '../types'
import { browserTimeZone, nextFullHourLocal } from '../utils/datetime'
import { SERVER_FIELD_MAP, type ServerFieldErrors, toAnalyzeRequest } from '../utils/form-request'
import { PlaceAutocomplete } from './PlaceAutocomplete'

interface TripFormProps {
  onSubmit: (request: AnalyzeTripRequest) => void
  isSubmitting: boolean
  serverFieldErrors?: ServerFieldErrors
}

export function TripForm({ onSubmit, isSubmitting, serverFieldErrors }: TripFormProps) {
  const schema = useMemo(() => createTripFormSchema(), [])
  const {
    control,
    register,
    handleSubmit,
    setError,
    formState: { errors },
  } = useForm<TripFormValues>({
    resolver: zodResolver(schema),
    mode: 'onTouched',
    defaultValues: {
      origin: null,
      destination: null,
      departureLocal: nextFullHourLocal(),
      loadWeightLb: 40_000,
      intervalMiles: DEFAULT_INTERVAL,
    },
  })

  useEffect(() => {
    if (!serverFieldErrors) return
    for (const [serverField, message] of Object.entries(serverFieldErrors)) {
      const formField = SERVER_FIELD_MAP[serverField as keyof typeof SERVER_FIELD_MAP]
      if (formField && message) setError(formField, { type: 'server', message })
    }
  }, [serverFieldErrors, setError])

  const timeZone = browserTimeZone()

  return (
    <form
      noValidate
      aria-label="Trip details"
      className="flex flex-col gap-4"
      onSubmit={handleSubmit((values) => onSubmit(toAnalyzeRequest(values)))}
    >
      <Controller
        control={control}
        name="origin"
        render={({ field }) => (
          <PlaceAutocomplete
            id="origin"
            label="Origin"
            placeholder="e.g. Chicago, IL"
            value={field.value}
            onChange={field.onChange}
            onBlur={field.onBlur}
            error={errors.origin?.message}
          />
        )}
      />
      <Controller
        control={control}
        name="destination"
        render={({ field }) => (
          <PlaceAutocomplete
            id="destination"
            label="Destination"
            placeholder="e.g. Denver, CO"
            value={field.value}
            onChange={field.onChange}
            onBlur={field.onBlur}
            error={errors.destination?.message}
          />
        )}
      />

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <Field
          id="departure"
          label="Departure"
          error={errors.departureLocal?.message}
          hint={`Your time zone: ${timeZone}`}
        >
          <input
            id="departure"
            type="datetime-local"
            className={inputClass}
            aria-invalid={Boolean(errors.departureLocal)}
            aria-describedby={describedBy('departure', errors.departureLocal?.message, true)}
            {...register('departureLocal')}
          />
        </Field>
        <Field
          id="load-weight"
          label="Load weight (lb)"
          error={errors.loadWeightLb?.message}
          hint="Cargo weight; affects wind risk."
        >
          <input
            id="load-weight"
            type="number"
            inputMode="numeric"
            min={1}
            max={MAX_LOAD_WEIGHT_LB}
            step={100}
            className={inputClass}
            aria-invalid={Boolean(errors.loadWeightLb)}
            aria-describedby={describedBy('load-weight', errors.loadWeightLb?.message, true)}
            {...register('loadWeightLb', { valueAsNumber: true })}
          />
        </Field>
      </div>

      <fieldset>
        <legend className="mb-1.5 text-sm font-medium text-slate-800">Weather checkpoint every</legend>
        <div className="grid grid-cols-3 gap-2">
          {CHECKPOINT_INTERVALS.map((interval) => (
            <label key={interval} className="cursor-pointer">
              <input
                type="radio"
                value={interval}
                className="peer sr-only"
                {...register('intervalMiles')}
              />
              <span
                className={cn(
                  'flex h-10 items-center justify-center rounded-md border border-slate-300 bg-white text-sm',
                  'peer-checked:border-slate-900 peer-checked:bg-slate-900 peer-checked:text-white',
                  'peer-focus-visible:ring-2 peer-focus-visible:ring-slate-900 peer-focus-visible:ring-offset-2',
                )}
              >
                {interval} mi
              </span>
            </label>
          ))}
        </div>
        {errors.intervalMiles && (
          <p className="mt-1 text-xs font-medium text-red-600">{errors.intervalMiles.message}</p>
        )}
      </fieldset>

      <Button type="submit" disabled={isSubmitting} className="w-full">
        {isSubmitting ? (
          <>
            <Loader2 aria-hidden className="size-4 animate-spin" /> Analyzing routes…
          </>
        ) : (
          <>
            <RouteIcon aria-hidden className="size-4" /> Analyze routes
          </>
        )}
      </Button>
    </form>
  )
}
