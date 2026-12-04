import { makeAnalysis } from '../test/fixtures'
import {
  checkpointMarkerStyle,
  countCheckpointLevels,
  heatmapAreaStyle,
  heatmapFrameCount,
  heatmapFrameTime,
  heatmapLevelAt,
  routeStyle,
} from './map'

const heatmap = {
  ...makeAnalysis().heatmap,
  start_time: '2026-12-06T14:00:00Z',
  points: [{ position: [41.9, -87.7] as [number, number], levels: [0, 1, 2, 3, 4, null] }],
}

describe('heatmap frames', () => {
  it('maps integer codes to backend level names per hour', () => {
    const levels = heatmap.points[0]!.levels
    expect([0, 1, 2, 3, 4].map((h) => heatmapLevelAt(heatmap, levels, h))).toEqual([
      'low',
      'moderate',
      'high',
      'severe',
      'no_travel',
    ])
  })

  it('treats null and missing frames as Unknown, never Low', () => {
    const levels = heatmap.points[0]!.levels
    expect(heatmapLevelAt(heatmap, levels, 5)).toBe('unknown')
    expect(heatmapLevelAt(heatmap, levels, 48)).toBe('unknown')
    expect(heatmapLevelAt({ ...heatmap, level_codes: ['low'] }, [3], 0)).toBe('unknown')
  })

  it('respects step_hours', () => {
    expect(heatmapLevelAt({ ...heatmap, step_hours: 2 }, [0, 2], 2)).toBe('high')
  })

  it('computes frame times and count from the payload', () => {
    expect(heatmapFrameTime(heatmap, 6)).toBe('2026-12-06T20:00:00.000Z')
    expect(heatmapFrameCount(heatmap)).toBe(6)
  })
})

describe('marker styles', () => {
  it('distinguishes elevated levels by size and outline, not only colour', () => {
    const [high, severe, noTravel] = (['high', 'severe', 'no_travel'] as const).map(checkpointMarkerStyle)
    expect(high!.radius).toBeLessThan(severe!.radius)
    expect(severe!.radius).toBeLessThan(noTravel!.radius)
    expect(noTravel!.weight).toBeGreaterThan(severe!.weight)
  })

  it('draws Unknown hollow and dashed so it cannot look safe', () => {
    const unknown = checkpointMarkerStyle('unknown')
    const low = checkpointMarkerStyle('low')
    expect(unknown.fillColor).toBe('#ffffff')
    expect(unknown.dashArray).toBeDefined()
    expect(unknown.fillColor).not.toBe(low.fillColor)
    expect(heatmapAreaStyle('unknown').dashArray).toBeDefined()
    expect(heatmapAreaStyle('unknown').fillColor).not.toBe(heatmapAreaStyle('low').fillColor)
  })

  it('gives each route a distinct line style', () => {
    const styles = [0, 1, 2].map(routeStyle)
    expect(new Set(styles.map((s) => s.color)).size).toBe(3)
  })

  it('counts checkpoint levels as reported', () => {
    expect(countCheckpointLevels(['low', 'low', 'unknown'])).toEqual({ low: 2, unknown: 1 })
  })
})
