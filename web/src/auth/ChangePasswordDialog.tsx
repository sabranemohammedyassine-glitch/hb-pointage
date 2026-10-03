import { TextField } from "@mui/material";
import { useMutation } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { api, unwrap } from "../api/client";
import { fieldErrors } from "../components/errors";
import { FormDialog } from "../components/FormDialog";
import { useNotify } from "../components/Notifier";
import { useAuth } from "./useAuth";

/** DE-WEB-01 password change. The API revokes all sessions, so the user signs in again. */
export function ChangePasswordDialog({ open, onClose }: { open: boolean; onClose: () => void }) {
  const { t } = useTranslation();
  const { logout } = useAuth();
  const notify = useNotify();
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const mutation = useMutation({
    mutationFn: () =>
      unwrap(
        api.POST("/api/v1/auth/change-password", {
          body: { current_password: current, new_password: next },
        }),
      ),
    onSuccess: async () => {
      notify(t("auth.passwordChanged"), "info");
      onClose();
      await logout();
    },
  });
  const errors = fieldErrors(mutation.error);
  return (
    <FormDialog
      open={open}
      title={t("auth.changePassword")}
      onClose={onClose}
      maxWidth="xs"
      onSubmit={() => mutation.mutate()}
      busy={mutation.isPending}
      error={mutation.error}
    >
      <TextField
        type="password"
        required
        autoComplete="current-password"
        label={t("auth.currentPassword")}
        value={current}
        onChange={(e) => setCurrent(e.target.value)}
      />
      <TextField
        type="password"
        required
        autoComplete="new-password"
        label={t("auth.newPassword")}
        value={next}
        onChange={(e) => setNext(e.target.value)}
        error={!!errors.new_password}
        helperText={errors.new_password}
      />
    </FormDialog>
  );
}
