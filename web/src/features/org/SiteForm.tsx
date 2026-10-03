import { InputAdornment, MenuItem, Stack, TextField } from "@mui/material";
import { useTranslation } from "react-i18next";

import { CompanyField } from "./CompanyField";
import { SiteMapPicker } from "./SiteMapPicker";

export const SITE_TYPES = [
  "HEAD_OFFICE",
  "AGENCY",
  "DEPOT",
  "CONSTRUCTION_SITE",
  "OPERATIONAL_UNIT",
  "RESIDENCE",
] as const;

export interface SiteFormState {
  company_id: number | "";
  name: string;
  city: string;
  address: string;
  site_type: (typeof SITE_TYPES)[number];
  lat: string;
  lng: string;
  radius_m: string;
  timezone: string;
  out_of_zone_policy: "" | "BLOCK" | "ACCEPT_WITH_ANOMALY";
}

export const EMPTY_SITE: SiteFormState = {
  company_id: "",
  name: "",
  city: "",
  address: "",
  site_type: "HEAD_OFFICE",
  lat: "",
  lng: "",
  radius_m: "100",
  timezone: "Africa/Casablanca",
  out_of_zone_policy: "",
};

const num = (v: string): number | null => (v.trim() === "" ? null : Number(v));

export function siteBody(f: SiteFormState) {
  return {
    name: f.name,
    city: f.city || null,
    address: f.address || null,
    site_type: f.site_type,
    lat: num(f.lat) ?? NaN,
    lng: num(f.lng) ?? NaN,
    radius_m: num(f.radius_m) ?? 0,
    timezone: f.timezone,
    out_of_zone_policy: f.out_of_zone_policy || null,
  };
}

interface Props {
  value: SiteFormState;
  onChange: (next: SiteFormState) => void;
  errors: Record<string, string>;
  showCompany: boolean;
}

/** Site fields + geofence map (FR-ORG-02, DE-WEB-03). */
export function SiteForm({ value: f, onChange, errors, showCompany }: Props) {
  const { t } = useTranslation();
  const set = (patch: Partial<SiteFormState>) => onChange({ ...f, ...patch });
  const radius = num(f.radius_m) ?? 0;

  return (
    <>
      {showCompany ? (
        <CompanyField
          value={f.company_id}
          onChange={(company_id) => set({ company_id })}
          error={errors.company_id}
        />
      ) : null}
      <TextField
        required
        autoFocus
        label={t("site.name")}
        value={f.name}
        onChange={(e) => set({ name: e.target.value })}
        error={!!errors.name}
        helperText={errors.name}
      />
      <Stack direction={{ xs: "column", sm: "row" }} gap={2}>
        <TextField
          select
          fullWidth
          label={t("site.type")}
          value={f.site_type}
          onChange={(e) => set({ site_type: e.target.value as SiteFormState["site_type"] })}
        >
          {SITE_TYPES.map((type) => (
            <MenuItem key={type} value={type}>
              {t(`site.types.${type}`)}
            </MenuItem>
          ))}
        </TextField>
        <TextField
          fullWidth
          label={t("site.city")}
          value={f.city}
          onChange={(e) => set({ city: e.target.value })}
        />
      </Stack>
      <TextField
        label={t("site.address")}
        value={f.address}
        onChange={(e) => set({ address: e.target.value })}
      />
      <SiteMapPicker
        lat={num(f.lat)}
        lng={num(f.lng)}
        radius={radius}
        onChange={({ lat, lng }) => set({ lat: String(lat), lng: String(lng) })}
      />
      <Stack direction={{ xs: "column", sm: "row" }} gap={2}>
        <TextField
          required
          fullWidth
          label={t("site.lat")}
          value={f.lat}
          inputMode="decimal"
          onChange={(e) => set({ lat: e.target.value })}
          error={!!errors.lat}
          helperText={errors.lat}
        />
        <TextField
          required
          fullWidth
          label={t("site.lng")}
          value={f.lng}
          inputMode="decimal"
          onChange={(e) => set({ lng: e.target.value })}
          error={!!errors.lng}
          helperText={errors.lng}
        />
        <TextField
          required
          fullWidth
          label={t("site.radius")}
          value={f.radius_m}
          type="number"
          onChange={(e) => set({ radius_m: e.target.value })}
          error={!!errors.radius_m}
          helperText={errors.radius_m}
          slotProps={{
            input: { endAdornment: <InputAdornment position="end">m</InputAdornment> },
            htmlInput: { min: 10, max: 10000, "data-testid": "radius-input" },
          }}
        />
      </Stack>
      <Stack direction={{ xs: "column", sm: "row" }} gap={2}>
        <TextField
          fullWidth
          label={t("site.timezone")}
          value={f.timezone}
          onChange={(e) => set({ timezone: e.target.value })}
          error={!!errors.timezone}
          helperText={errors.timezone}
        />
        <TextField
          select
          fullWidth
          label={t("site.outOfZonePolicy")}
          value={f.out_of_zone_policy}
          onChange={(e) =>
            set({ out_of_zone_policy: e.target.value as SiteFormState["out_of_zone_policy"] })
          }
        >
          <MenuItem value="">{t("site.policyDefault")}</MenuItem>
          <MenuItem value="BLOCK">{t("site.policies.BLOCK")}</MenuItem>
          <MenuItem value="ACCEPT_WITH_ANOMALY">{t("site.policies.ACCEPT_WITH_ANOMALY")}</MenuItem>
        </TextField>
      </Stack>
    </>
  );
}
