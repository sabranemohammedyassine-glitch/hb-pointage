import "leaflet/dist/leaflet.css";

import { Box } from "@mui/material";
import { latLngBounds } from "leaflet";
import { useEffect } from "react";
import { Circle, CircleMarker, MapContainer, TileLayer, Tooltip, useMap } from "react-leaflet";

import { DEFAULT_CENTER } from "../features/org/SiteMapPicker";

export interface MapSite {
  id: number;
  name: string;
  lat: number;
  lng: number;
  radius_m: number;
}

export interface MapPoint {
  id: number;
  lat: number | null;
  lng: number | null;
  label: string;
  kind: "IN" | "OUT";
  faded?: boolean;
}

interface Props {
  sites: MapSite[];
  points: MapPoint[];
  height?: number;
}

/** Zooms to show every site and punch (several sites can be far apart). */
function FitBounds({ coords }: { coords: [number, number][] }) {
  const map = useMap();
  const key = JSON.stringify(coords);
  useEffect(() => {
    const all = JSON.parse(key) as [number, number][];
    if (all.length > 1) map.fitBounds(latLngBounds(all), { padding: [30, 30], maxZoom: 17 });
  }, [map, key]);
  return null;
}

/** Punch positions around the site geofences (FR-DSH-05/06, DE-WEB-06/07). */
export function PunchMap({ sites, points, height = 260 }: Props) {
  const located = points.filter((p) => p.lat !== null && p.lng !== null);
  const first = located[0];
  const center: [number, number] = sites[0]
    ? [sites[0].lat, sites[0].lng]
    : first
      ? [first.lat as number, first.lng as number]
      : DEFAULT_CENTER;
  return (
    <Box
      sx={{ height, borderRadius: 1, overflow: "hidden", border: 1, borderColor: "divider" }}
      data-testid="punch-map"
    >
      <MapContainer center={center} zoom={16} style={{ height: "100%" }}>
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
        />
        <FitBounds
          coords={[
            ...sites.map((s): [number, number] => [s.lat, s.lng]),
            ...located.map((p): [number, number] => [p.lat as number, p.lng as number]),
          ]}
        />
        {sites.map((s) => (
          <Circle
            key={`site-${s.id}`}
            center={[s.lat, s.lng]}
            radius={s.radius_m}
            pathOptions={{ color: "#1565c0", fillOpacity: 0.12 }}
          >
            <Tooltip>{s.name}</Tooltip>
          </Circle>
        ))}
        {located.map((p) => (
          <CircleMarker
            key={p.id}
            center={[p.lat as number, p.lng as number]}
            radius={6}
            pathOptions={{
              color: p.kind === "IN" ? "#2e7d32" : "#c62828",
              fillOpacity: p.faded ? 0.25 : 0.9,
            }}
          >
            <Tooltip>{p.label}</Tooltip>
          </CircleMarker>
        ))}
      </MapContainer>
    </Box>
  );
}
