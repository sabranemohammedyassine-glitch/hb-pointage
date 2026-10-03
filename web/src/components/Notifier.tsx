import { Alert, Snackbar } from "@mui/material";
import { createContext, useCallback, useContext, useState } from "react";

type Severity = "success" | "error" | "info";
type Notify = (message: string, severity?: Severity) => void;

const NotifierContext = createContext<Notify>(() => undefined);

export function NotifierProvider({ children }: { children: React.ReactNode }) {
  const [state, setState] = useState<{ message: string; severity: Severity } | null>(null);
  const notify = useCallback<Notify>((message, severity = "success") => {
    setState({ message, severity });
  }, []);
  return (
    <NotifierContext.Provider value={notify}>
      {children}
      <Snackbar
        open={!!state}
        autoHideDuration={4000}
        onClose={() => setState(null)}
        anchorOrigin={{ vertical: "bottom", horizontal: "center" }}
      >
        {state ? (
          <Alert severity={state.severity} onClose={() => setState(null)} variant="filled">
            {state.message}
          </Alert>
        ) : undefined}
      </Snackbar>
    </NotifierContext.Provider>
  );
}

export function useNotify(): Notify {
  return useContext(NotifierContext);
}
