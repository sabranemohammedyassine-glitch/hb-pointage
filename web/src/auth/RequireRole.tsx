import { Box, CircularProgress, Typography } from "@mui/material";
import { useTranslation } from "react-i18next";
import { Navigate, Outlet, useLocation } from "react-router-dom";

import type { Role } from "./AuthProvider";
import { useAuth } from "./useAuth";

/**
 * Route guard (DE-WEB cross-cutting). Without `roles`, any signed-in web user passes.
 * The API enforces the same rules server-side (NFR-SEC-03); this only shapes the UI.
 */
export function RequireRole({ roles }: { roles?: Role[] }) {
  const { me, loading, hasRole } = useAuth();
  const location = useLocation();
  const { t } = useTranslation();

  if (loading) {
    return (
      <Box display="flex" justifyContent="center" mt={8}>
        <CircularProgress aria-label={t("common.loading")} />
      </Box>
    );
  }
  if (!me) return <Navigate to="/login" replace state={{ from: location }} />;
  if (me.kind !== "user" || (roles && !hasRole(...roles))) {
    return (
      <Box p={4}>
        <Typography variant="h5" gutterBottom>
          {t("errors.forbiddenTitle")}
        </Typography>
        <Typography color="text.secondary">{t("errors.forbiddenBody")}</Typography>
      </Box>
    );
  }
  return <Outlet />;
}
