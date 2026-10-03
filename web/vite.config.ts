import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

// In docker compose the API is reachable as http://api:8000; locally as localhost:8000.
const apiTarget = process.env.VITE_API_PROXY_TARGET ?? "http://localhost:8000";

export default defineConfig({
  plugins: [react()],
  build: {
    chunkSizeWarningLimit: 600, // the MUI vendor chunk (≈170 kB gzipped)
    rollupOptions: {
      output: {
        // Long-lived vendor chunks: the app chunk changes, these rarely do.
        manualChunks: {
          mui: ["@mui/material", "@mui/icons-material", "@emotion/react", "@emotion/styled"],
          grid: ["@mui/x-data-grid"],
          charts: ["@mui/x-charts"],
          map: ["leaflet", "react-leaflet"],
        },
      },
    },
  },
  server: {
    // Same-origin /api keeps the refresh cookie SameSite=Strict (DE-WEB-01).
    proxy: { "/api": { target: apiTarget, changeOrigin: false } },
  },
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: ["src/test/setup.ts"],
    css: false,
  },
});
