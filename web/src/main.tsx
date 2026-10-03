import "./i18n";

import { CssBaseline, ThemeProvider } from "@mui/material";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter } from "react-router-dom";

import { ApiError } from "./api/client";
import { App } from "./app/App";
import { theme } from "./app/theme";
import { AuthProvider } from "./auth/AuthProvider";
import { NotifierProvider } from "./components/Notifier";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 30_000,
      // Client errors (403, 404, 422) will not succeed on retry.
      retry: (count, error) =>
        !(error instanceof ApiError && error.problem.status < 500) && count < 2,
    },
  },
});

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <ThemeProvider theme={theme}>
        <CssBaseline />
        <NotifierProvider>
          <BrowserRouter>
            <AuthProvider>
              <App />
            </AuthProvider>
          </BrowserRouter>
        </NotifierProvider>
      </ThemeProvider>
    </QueryClientProvider>
  </StrictMode>,
);
