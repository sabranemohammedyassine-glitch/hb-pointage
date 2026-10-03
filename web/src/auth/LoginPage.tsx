import { Alert, Box, Button, Paper, Stack, TextField, Typography } from "@mui/material";
import { useMutation } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Navigate, useLocation, useNavigate } from "react-router-dom";

import { errorMessage } from "../components/errors";
import { useAuth } from "./useAuth";

export function LoginPage() {
  const { t } = useTranslation();
  const { me, login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const from = (location.state as { from?: Location } | null)?.from?.pathname ?? "/";
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const mutation = useMutation({
    mutationFn: () => login(email.trim(), password),
    onSuccess: () => navigate(from, { replace: true }),
  });

  if (me) return <Navigate to={from} replace />;

  return (
    <Box
      sx={{
        minHeight: "100vh",
        display: "grid",
        placeItems: "center",
        p: 2,
        bgcolor: "background.default",
      }}
    >
      <Paper sx={{ p: { xs: 3, sm: 4 }, width: "100%", maxWidth: 400 }}>
        <Box
          component="form"
          noValidate
          onSubmit={(e) => {
            e.preventDefault();
            mutation.mutate();
          }}
        >
          <Stack spacing={2}>
            <div>
              <Typography variant="h5" component="h1">
                {t("app.title")}
              </Typography>
              <Typography color="text.secondary">{t("app.company")}</Typography>
            </div>
            <Typography variant="h6" component="h2">
              {t("auth.loginTitle")}
            </Typography>
            {mutation.error ? (
              <Alert severity="error">{errorMessage(mutation.error, t)}</Alert>
            ) : null}
            <TextField
              label={t("auth.email")}
              type="email"
              autoComplete="username"
              required
              autoFocus
              value={email}
              onChange={(e) => setEmail(e.target.value)}
            />
            <TextField
              label={t("auth.password")}
              type="password"
              autoComplete="current-password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
            <Button
              type="submit"
              variant="contained"
              size="large"
              disabled={mutation.isPending || !email || !password}
            >
              {t("auth.submit")}
            </Button>
          </Stack>
        </Box>
      </Paper>
    </Box>
  );
}
