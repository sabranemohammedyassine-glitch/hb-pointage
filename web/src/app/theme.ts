import { createTheme } from "@mui/material/styles";
import { frFR as coreFr } from "@mui/material/locale";
import { frFR as gridFr } from "@mui/x-data-grid/locales";

export const theme = createTheme(
  {
    palette: {
      primary: { main: "#1565c0" },
      secondary: { main: "#00897b" },
      background: { default: "#f5f7fa" },
    },
    shape: { borderRadius: 8 },
  },
  coreFr,
  gridFr,
);
