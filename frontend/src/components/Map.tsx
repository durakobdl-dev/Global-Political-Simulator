import 'leaflet/dist/leaflet.css'
import { MapContainer, GeoJSON } from 'react-leaflet'
import type { FeatureCollection, Geometry } from 'geojson'
import geoJson from '../lib/geo/countries.geo.json'

export interface MetricValue {
  /** Value of the active metric for a country id (0 when unknown). */
  get: (id: string) => number
  /** CSS fill colour for a metric value. */
  color: (v: number) => string
}

interface MapProps {
  metric: MetricValue
  onCountryClick: (id: string) => void
}

const UNKNOWN = '#334155'

const collection = geoJson as FeatureCollection<Geometry>

export default function Map({ metric, onCountryClick }: MapProps) {
  return (
    <div className="relative h-full w-full">
      <MapContainer
        center={[20, 0]}
        zoom={2}
        style={{ height: '100%', width: '100%', background: '#0b0f14' }}
        worldCopyJump
        attributionControl={false}
      >
        <GeoJSON
          data={collection}
          style={(feature) => {
            const id = (feature as unknown as { id?: string }).id ?? ''
            const v = metric.get(id)
            return {
              color: '#0b0f14',
              weight: 1,
              fillOpacity: 0.85,
              fillColor: v > 0 ? metric.color(v) : UNKNOWN,
            }
          }}
          onEachFeature={(feature, layer) => {
            const id = (feature as unknown as { id?: string }).id ?? ''
            const name = ((feature.properties as { name?: string })?.name ?? id) as string
            layer.bindTooltip(name)
            layer.on('click', () => onCountryClick(id))
          }}
        />
      </MapContainer>
    </div>
  )
}
