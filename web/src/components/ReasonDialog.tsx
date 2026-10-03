import { TextField } from "@mui/material";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";

import { FormDialog } from "./FormDialog";

interface Props {
  open: boolean;
  title: string;
  help?: string;
  busy?: boolean;
  error?: unknown;
  submitLabel?: string;
  onClose: () => void;
  onSubmit: (reason: string) => void;
  children?: React.ReactNode;
}

/** Asks for the mandatory reason of an audited action (revert, reject, lock…). */
export function ReasonDialog({ open, title, help, onSubmit, children, ...rest }: Props) {
  const { t } = useTranslation();
  const [reason, setReason] = useState("");
  const [touched, setTouched] = useState(false);
  useEffect(() => {
    if (open) {
      setReason("");
      setTouched(false);
    }
  }, [open]);
  const invalid = reason.trim().length < 3;
  return (
    <FormDialog
      open={open}
      title={title}
      onSubmit={() => {
        setTouched(true);
        if (!invalid) onSubmit(reason.trim());
      }}
      {...rest}
    >
      {children}
      <TextField
        autoFocus
        required
        multiline
        minRows={2}
        label={t("common.reason")}
        value={reason}
        onChange={(e) => setReason(e.target.value)}
        error={touched && invalid}
        helperText={touched && invalid ? t("correction.errors.reason") : help}
      />
    </FormDialog>
  );
}
