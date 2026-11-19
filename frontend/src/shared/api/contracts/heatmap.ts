import type { Feature, FeatureCollection, Point } from 'geojson'

type HeatmapProperties = {
  id: number
  building_id: number
  label: string
  report_count: number
  intensity: number
  incident_ids: string[]
  report_ids: string[]
}

export type HeatmapFeature = Feature<Point, HeatmapProperties>
export type MapData = {
  evaluated_at: string
  filters: object
  layers: { heatmap: FeatureCollection<Point, HeatmapProperties> }
  scale: { min: number; max: number }
}
