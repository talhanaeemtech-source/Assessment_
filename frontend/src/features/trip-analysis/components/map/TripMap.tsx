import { latLngBounds, type CircleMarker as LeafletCircleMarker } from 'leaflet'
import { useEffect, useMemo, useRef } from 'react'
import { Circle, CircleMarker, MapContainer, Pane, Polyline, Popup, TileLayer, Tooltip, useMap, ZoomControl } from 'react-leaflet'

import type { RouteAnalysis, TripAnalysis } from '../../types'
import { formatDuration, formatMiles } from '../../utils/format'
import { checkpointMarkerStyle, checkpointTitle, heatmapAreaStyle, heatmapLevelAt, routeStyle } from '../../utils/map'
import { RISK_LABEL } from '../../utils/risk'
import { CheckpointDetails } from '../CheckpointDetails'

export interface CheckpointFocus {
  index: number
  nonce: number
}

export interface TripMapProps {
  analysis: TripAnalysis | undefined
  selectedRouteId: string | null
  onSelectRoute: (routeId: string) => void
  showHeatmap: boolean
  hour: number
  checkpointFocus: CheckpointFocus | null
}

const US_CENTER: [number, number] = [39.5, -98.35]
// Radius of a heatmap cell; the backend snaps corridor points to a 0.1° grid (~7 mi).
const HEATMAP_RADIUS_M = 14_000

/** Leaflet's container is focusable but unnamed; give it a name and keyboard hint. */
function ContainerA11y() {
  const map = useMap()
  useEffect(() => {
    const el = map.getContainer()
    el.setAttribute('role', 'region')
    el.setAttribute('aria-label', 'Route map. Arrow keys pan, plus and minus zoom.')
    el.setAttribute('aria-roledescription', 'map')
  }, [map])
  return null
}

/** Fits all routes when a new trip arrives, and the selected route when the selection changes. */
function Viewport({ analysis, selectedRoute }: { analysis: TripAnalysis | undefined; selectedRoute: RouteAnalysis | undefined }) {
  const map = useMap()
  const lastRequestId = useRef<string | null>(null)

  useEffect(() => {
    if (!analysis) return
    map.invalidateSize()
    const isNewTrip = lastRequestId.current !== analysis.request_id
    lastRequestId.current = analysis.request_id
    const points = isNewTrip || !selectedRoute ? analysis.routes.flatMap((r) => r.geometry) : selectedRoute.geometry
    if (points.length === 0) return
    map.fitBounds(latLngBounds(points), { padding: [32, 32] })
  }, [map, analysis, selectedRoute])

  return null
}

function midpoint(route: RouteAnalysis): [number, number] | undefined {
  return route.geometry[Math.floor(route.geometry.length / 2)]
}

function RouteLine({
  route,
  providerIndex,
  isSelected,
  isRecommended,
  onSelect,
}: {
  route: RouteAnalysis
  providerIndex: number
  isSelected: boolean
  isRecommended: boolean
  onSelect: (id: string) => void
}) {
  const style = routeStyle(providerIndex)
  const label = `${route.label}${isRecommended ? ' (recommended)' : ''} · rank ${route.rank} · ${formatMiles(route.distance_miles)} · ${formatDuration(route.duration_hours)}`
  const handlers = { click: () => onSelect(route.id) }
  const center = midpoint(route)
  return (
    <>
      {isSelected && (
        <Polyline positions={route.geometry} pathOptions={{ color: '#ffffff', weight: 10, opacity: 0.9 }} interactive={false} />
      )}
      <Polyline
        positions={route.geometry}
        // className must be a constructor option: Leaflet ignores it in later setStyle() calls.
        className={`route-line route-line-${route.id}`}
        pathOptions={{
          color: style.color,
          dashArray: isSelected ? undefined : style.dashArray,
          weight: isSelected ? 6 : 4,
          opacity: isSelected ? 1 : 0.55,
        }}
        eventHandlers={handlers}
      >
        <Tooltip sticky>{isSelected ? label : `${label} · click to select`}</Tooltip>
      </Polyline>
      {/* Wide transparent hit area so thin lines are easy to click or tap. */}
      <Polyline
        positions={route.geometry}
        className={`route-hit route-hit-${route.id}`}
        pathOptions={{ opacity: 0, weight: 18 }}
        eventHandlers={handlers}
      />
      {isRecommended && center && (
        <CircleMarker center={center} radius={0} pathOptions={{ opacity: 0, fillOpacity: 0 }} interactive={false}>
          <Tooltip permanent direction="top" offset={[0, -6]}>
            ★ Recommended: {route.label}
          </Tooltip>
        </CircleMarker>
      )}
    </>
  )
}

function CheckpointMarkers({ route, focus }: { route: RouteAnalysis; focus: CheckpointFocus | null }) {
  const map = useMap()
  const markers = useRef(new Map<number, LeafletCircleMarker>())

  useEffect(() => {
    if (!focus) return
    const marker = markers.current.get(focus.index)
    if (!marker) return
    map.setView(marker.getLatLng(), Math.max(map.getZoom(), 7))
    marker.openPopup()
  }, [focus, map])

  return (
    <>
      {route.checkpoints.map((cp) => (
        <CircleMarker
          key={cp.index}
          ref={(m) => {
            if (m) markers.current.set(cp.index, m)
            else markers.current.delete(cp.index)
          }}
          center={cp.position}
          className={`checkpoint-marker checkpoint-${cp.index} checkpoint-level-${cp.risk.overall}`}
          pathOptions={checkpointMarkerStyle(cp.risk.overall)}
          radius={checkpointMarkerStyle(cp.risk.overall).radius}
        >
          <Tooltip direction="top" offset={[0, -6]}>
            {checkpointTitle(cp)} · {RISK_LABEL[cp.risk.overall]}
          </Tooltip>
          {/* Popups open upward and pan toward the top; the zoom control sits bottom-right, out of the way. */}
          <Popup maxWidth={300} autoPanPaddingTopLeft={[12, 12]} autoPanPaddingBottomRight={[60, 12]}>
            <CheckpointDetails checkpoint={cp} routeLabel={route.label} routeMiles={route.distance_miles} />
          </Popup>
        </CircleMarker>
      ))}
    </>
  )
}

function HeatmapLayer({ heatmap, hour }: { heatmap: TripAnalysis['heatmap']; hour: number }) {
  return (
    <>
      {heatmap.points.map((point) => {
        const level = heatmapLevelAt(heatmap, point.levels, hour)
        return (
          <Circle
            key={`${point.position[0]},${point.position[1]}`}
            center={point.position}
            radius={HEATMAP_RADIUS_M}
            pathOptions={heatmapAreaStyle(level)}
            interactive={false}
          />
        )
      })}
    </>
  )
}

export default function TripMap({ analysis, selectedRouteId, onSelectRoute, showHeatmap, hour, checkpointFocus }: TripMapProps) {
  const routes = useMemo(() => analysis?.routes ?? [], [analysis])
  const selectedRoute = routes.find((r) => r.id === selectedRouteId)
  const recommendedId = analysis?.recommendation.route_id ?? null
  // Draw unselected routes first so the selected one sits on top.
  const ordered = routes.map((route, providerIndex) => ({ route, providerIndex }))
  const unselected = ordered.filter(({ route }) => route.id !== selectedRouteId)
  const selected = ordered.find(({ route }) => route.id === selectedRouteId)

  return (
    <MapContainer
      center={US_CENTER}
      zoom={4}
      zoomSnap={0.25}
      zoomControl={false}
      className="size-full rounded-md"
      scrollWheelZoom
    >
      <TileLayer
        attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
        url="https://tile.openstreetmap.org/{z}/{x}/{y}.png"
        maxZoom={18}
      />
      <ZoomControl position="bottomright" />
      <ContainerA11y />
      <Viewport analysis={analysis} selectedRoute={selectedRoute} />
      {/* Panes are created once; their layers come and go. Heatmap below routes, checkpoints above. */}
      <Pane name="heatmap" style={{ zIndex: 350 }}>
        {analysis && showHeatmap && <HeatmapLayer heatmap={analysis.heatmap} hour={hour} />}
      </Pane>
      {unselected.map(({ route, providerIndex }) => (
        <RouteLine
          key={route.id}
          route={route}
          providerIndex={providerIndex}
          isSelected={false}
          isRecommended={route.id === recommendedId}
          onSelect={onSelectRoute}
        />
      ))}
      {selected && (
        <RouteLine
          key={`${selected.route.id}-selected`}
          route={selected.route}
          providerIndex={selected.providerIndex}
          isSelected
          isRecommended={selected.route.id === recommendedId}
          onSelect={onSelectRoute}
        />
      )}
      <Pane name="checkpoints" style={{ zIndex: 450 }}>
        {selectedRoute && (
          <CheckpointMarkers key={`${analysis?.request_id}-${selectedRoute.id}`} route={selectedRoute} focus={checkpointFocus} />
        )}
      </Pane>
      {analysis && (
        <>
          <CircleMarker center={analysis.input.origin.position} radius={7} pathOptions={{ color: '#0f172a', weight: 3, fillColor: '#ffffff', fillOpacity: 1 }}>
            <Tooltip permanent direction="left" offset={[-8, 0]}>Start</Tooltip>
          </CircleMarker>
          <CircleMarker center={analysis.input.destination.position} radius={7} pathOptions={{ color: '#0f172a', weight: 3, fillColor: '#0f172a', fillOpacity: 1 }}>
            <Tooltip permanent direction="right" offset={[8, 0]}>End</Tooltip>
          </CircleMarker>
        </>
      )}
    </MapContainer>
  )
}
