import {
  Alert,
  Button,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  Stack,
  Typography,
} from "@mui/material";
import { useTranslation } from "react-i18next";

interface Props {
  credentials: { mobile_login: string; pin: string } | null;
  onClose: () => void;
}

/** Shows a generated PIN exactly once; the server only stores its hash. */
export function CredentialsDialog({ credentials, onClose }: Props) {
  const { t } = useTranslation();
  return (
    <Dialog open={!!credentials} onClose={onClose} maxWidth="xs" fullWidth>
      <DialogTitle>{t("employee.credentialsTitle")}</DialogTitle>
      <DialogContent>
        <Stack spacing={2}>
          <Alert severity="warning">{t("employee.credentialsHelp")}</Alert>
          <Typography>
            {t("employee.mobileLogin")} : <strong>{credentials?.mobile_login}</strong>
          </Typography>
          <Typography>
            PIN :{" "}
            <strong
              data-testid="generated-pin"
              style={{ fontSize: "1.4em", letterSpacing: "0.2em" }}
            >
              {credentials?.pin}
            </strong>
          </Typography>
        </Stack>
      </DialogContent>
      <DialogActions>
        <Button variant="contained" onClick={onClose}>
          {t("common.close")}
        </Button>
      </DialogActions>
    </Dialog>
  );
}
