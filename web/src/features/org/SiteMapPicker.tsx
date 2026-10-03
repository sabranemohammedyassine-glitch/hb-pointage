import "leaflet/dist/leaflet.css";

import { Box, Typography } from "@mui/material";
import { useEffect } from "react";
import { useTranslation } from "react-i18next";
import { Circle, CircleMarker, MapContainer, TileLayer, useMap, useMapEvents } from "react-leaflet";

/** Default view when a site has no position yet: Rabat. */
export const DEFAULT_CENTER: [number, number] = [34.020882, -6.84165];

interface Props {
  lat: number | null;
  lng: number | null;
  radius: number;
  onChange: (pos: { lat: number; lng: number }) => void;
  height?: number;
}

function ClickToPlace({ onChange }: Pick<Props, "onChange">) {
  useMapEvents({
    click(e) {
      onChange({ lat: round6(e.latlng.lat), lng: round6(e.latlng.lng) });
    },
  });
  return null;
}

/** Follows the centre when it changes (map click or typed coordinates). */
function Recenter({ lat, lng }: { lat: number; lng: number }) {
  const map = useMap();
  useEffect(() => {
    map.setView([lat, lng], Math.max(map.getZoom(), 16), { animate: true });
  }, [map, lat, lng]);
  return null;
}

const round6 = (v: number) => Math.round(v * 1e6) / 1e6;

/**
 * Geofence editor (DE-WEB-03): click to set the site centre; the circle shows the
 * authorised punch radius bound to the form's `radius_m`.
 */
export function SiteMapPicker({ lat, lng, radius, onChange, height = 280 }: Props) {
  const { t } = useTranslation();
  const hasPos = lat !== null && lng !== null && !Number.isNaN(lat) && !Number.isNaN(lng);
  const center: [number, number] = hasPos ? [lat, lng] : DEFAULT_CENTER;

  return (
    <Box>
      <Box sx={{ height, borderRadius: 1, overflow: "hidden", border: 1, borderColor: "divider" }}>
        <MapContainer center={center} zoom={hasPos ? 17 : 12} style={{ height: "100%" }}>
          <TileLayer
            attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
            url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
          />
          <ClickToPlace onChange={onChange} />
          {hasPos ? (
            <>
              <Recenter lat={center[0]} lng={center[1]} />
              <Circle
                center={center}
                radius={radius > 0 ? radius : 1}
                pathOptions={{ color: "#1565c0", fillOpacity: 0.15 }}
              />
              <CircleMarker
                center={center}
                radius={5}
                pathOptions={{ color: "#0d47a1", fillOpacity: 1 }}
              />
            </>
          ) : null}
        </MapContainer>
      </Box>
      <Typography variant="caption" color="text.secondary">
        {t("site.mapHelp")}
      </Typography>
    </Box>
  );
}
