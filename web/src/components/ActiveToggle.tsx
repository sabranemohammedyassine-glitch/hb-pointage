import {
  Button,
  Dialog,
  DialogActions,
  DialogContent,
  DialogContentText,
  DialogTitle,
} from "@mui/material";
import { useMutation } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { errorMessage } from "./errors";
import { useNotify } from "./Notifier";

interface Props {
  name: string;
  active: boolean;
  onToggle: (active: boolean) => Promise<unknown>;
  onDone: () => void;
  disabled?: boolean;
}

/**
 * Deactivate/reactivate button. There is no delete anywhere in the UI: referenced
 * entities are deactivated so history stays intact (FR-ORG-08).
 */
export function ActiveToggle({ name, active, onToggle, onDone, disabled }: Props) {
  const { t } = useTranslation();
  const notify = useNotify();
  const [confirm, setConfirm] = useState(false);
  const mutation = useMutation({
    mutationFn: (next: boolean) => onToggle(next),
    onSuccess: () => {
      setConfirm(false);
      notify(t("common.saved"));
      onDone();
    },
    onError: (e) => notify(errorMessage(e, t), "error"),
  });

  if (!active) {
    return (
      <Button
        size="small"
        disabled={disabled || mutation.isPending}
        onClick={() => mutation.mutate(true)}
      >
        {t("common.activate")}
      </Button>
    );
  }
  return (
    <>
      <Button size="small" color="warning" disabled={disabled} onClick={() => setConfirm(true)}>
        {t("common.deactivate")}
      </Button>
      <Dialog open={confirm} onClose={() => setConfirm(false)}>
        <DialogTitle>{t("common.deactivate")}</DialogTitle>
        <DialogContent>
          <DialogContentText>{t("common.confirmDeactivate", { name })}</DialogContentText>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setConfirm(false)}>{t("common.cancel")}</Button>
          <Button
            color="warning"
            variant="contained"
            disabled={mutation.isPending}
            onClick={() => mutation.mutate(false)}
          >
            {t("common.confirm")}
          </Button>
        </DialogActions>
      </Dialog>
    </>
  );
}
