import { MenuItem, TextField } from "@mui/material";
import { useQuery } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";

import { useAuth } from "../../auth/useAuth";
import { allActiveCompanies, keys } from "./api";

interface Props {
  value: number | "";
  onChange: (id: number | "") => void;
  error?: string;
}

/** Company picker, shown to the Super-Admin only (others always write to their own). */
export function CompanyField({ value, onChange, error }: Props) {
  const { t } = useTranslation();
  const { hasRole } = useAuth();
  const isSuperAdmin = hasRole("SUPER_ADMIN");
  const companies = useQuery({
    queryKey: [...keys.companies, "options"],
    queryFn: allActiveCompanies,
    enabled: isSuperAdmin,
  });
  if (!isSuperAdmin) return null;
  return (
    <TextField
      select
      required
      label={t("common.company")}
      value={value}
      onChange={(e) => onChange(e.target.value === "" ? "" : Number(e.target.value))}
      error={!!error}
      helperText={error}
    >
      {(companies.data ?? []).map((c) => (
        <MenuItem key={c.id} value={c.id}>
          {c.name}
        </MenuItem>
      ))}
    </TextField>
  );
}
