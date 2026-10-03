import AddIcon from "@mui/icons-material/Add";
import ContentCopyIcon from "@mui/icons-material/ContentCopy";
import {
  Alert,
  Box,
  Button,
  MenuItem,
  Paper,
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableRow,
  TextField,
  Typography,
} from "@mui/material";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { useAuth } from "../../auth/useAuth";
import { ActiveChip } from "../../components/ActiveChip";
import { ActiveToggle } from "../../components/ActiveToggle";
import { errorMessage, fieldErrors } from "../../components/errors";
import { FormDialog } from "../../components/FormDialog";
import { useNotify } from "../../components/Notifier";
import { PageHeader } from "../../components/PageHeader";
import { CompanyField } from "../org/CompanyField";
import {
  copyHolidays,
  createHoliday,
  keys,
  listHolidays,
  setHolidayActive,
  updateHoliday,
  type Holiday,
} from "./api";

const THIS_YEAR = new Date().getFullYear();
const YEARS = [THIS_YEAR - 1, THIS_YEAR, THIS_YEAR + 1];

/** FR-PLN-06: public holidays of the company, year by year. */
export function HolidaysPage() {
  const { t } = useTranslation();
  const { hasRole } = useAuth();
  const canWrite = hasRole("SUPER_ADMIN", "COMPANY_ADMIN");
  const qc = useQueryClient();
  const notify = useNotify();
  const [year, setYear] = useState(THIS_YEAR);
  const [editing, setEditing] = useState<Holiday | "new" | null>(null);
  const [form, setForm] = useState({ company_id: "" as number | "", day: "", label: "" });
  const [copying, setCopying] = useState(false);

  const holidays = useQuery({
    queryKey: [...keys.holidays, year],
    queryFn: () => listHolidays({ page: 1, size: 200, year }),
  });
  const refresh = () => void qc.invalidateQueries({ queryKey: keys.holidays });

  const save = useMutation({
    mutationFn: () =>
      editing === "new"
        ? createHoliday({ company_id: form.company_id || null, day: form.day, label: form.label })
        : updateHoliday((editing as Holiday).id, { day: form.day, label: form.label }),
    onSuccess: () => {
      setEditing(null);
      notify(t("common.saved"));
      refresh();
    },
  });
  const copy = useMutation({
    mutationFn: () => copyHolidays({ from_year: year - 1, to_year: year }),
    onSuccess: (created) => {
      setCopying(false);
      notify(t("holiday.copied", { count: created.length }));
      refresh();
    },
  });
  const errors = fieldErrors(save.error);

  const open = (h: Holiday | "new") => {
    save.reset();
    setForm(
      h === "new"
        ? { company_id: "", day: `${year}-01-01`, label: "" }
        : { company_id: h.company_id, day: h.day, label: h.label },
    );
    setEditing(h);
  };

  return (
    <>
      <PageHeader
        title={t("holiday.title")}
        actions={
          canWrite ? (
            <>
              <Button
                startIcon={<ContentCopyIcon />}
                onClick={() => {
                  copy.reset();
                  setCopying(true);
                }}
              >
                {t("holiday.copyPrevious", { year: year - 1 })}
              </Button>
              <Button variant="contained" startIcon={<AddIcon />} onClick={() => open("new")}>
                {t("holiday.new")}
              </Button>
            </>
          ) : null
        }
      >
        <TextField
          select
          size="small"
          label={t("holiday.year")}
          value={year}
          onChange={(e) => setYear(Number(e.target.value))}
        >
          {YEARS.map((y) => (
            <MenuItem key={y} value={y}>
              {y}
            </MenuItem>
          ))}
        </TextField>
      </PageHeader>

      <Paper variant="outlined" sx={{ p: 2 }}>
        <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>
          {t("holiday.help")}
        </Typography>
        {holidays.error ? (
          <Alert severity="error">{errorMessage(holidays.error, t)}</Alert>
        ) : (
          <Box sx={{ overflowX: "auto" }}>
            <Table size="small">
              <TableHead>
                <TableRow>
                  <TableCell>{t("holiday.day")}</TableCell>
                  <TableCell>{t("holiday.label")}</TableCell>
                  <TableCell>{t("common.status")}</TableCell>
                  <TableCell />
                </TableRow>
              </TableHead>
              <TableBody>
                {(holidays.data?.items ?? []).map((h) => (
                  <TableRow key={h.id}>
                    <TableCell sx={{ whiteSpace: "nowrap" }}>
                      {new Date(`${h.day}T12:00:00Z`).toLocaleDateString("fr-FR", {
                        weekday: "long",
                        day: "numeric",
                        month: "long",
                      })}
                    </TableCell>
                    <TableCell>{h.label}</TableCell>
                    <TableCell>
                      <ActiveChip active={h.active} />
                    </TableCell>
                    <TableCell align="right" sx={{ whiteSpace: "nowrap" }}>
                      {canWrite ? (
                        <>
                          <Button size="small" onClick={() => open(h)}>
                            {t("common.edit")}
                          </Button>
                          <ActiveToggle
                            name={h.label}
                            active={h.active}
                            onToggle={(a) => setHolidayActive(h.id, a)}
                            onDone={refresh}
                          />
                        </>
                      ) : null}
                    </TableCell>
                  </TableRow>
                ))}
                {holidays.data?.items.length === 0 ? (
                  <TableRow>
                    <TableCell colSpan={4}>{t("holiday.empty", { year })}</TableCell>
                  </TableRow>
                ) : null}
              </TableBody>
            </Table>
          </Box>
        )}
      </Paper>

      <FormDialog
        open={editing !== null}
        maxWidth="xs"
        title={editing === "new" ? t("holiday.new") : t("common.edit")}
        onClose={() => setEditing(null)}
        onSubmit={() => save.mutate()}
        busy={save.isPending}
        error={save.error}
      >
        {editing === "new" ? (
          <CompanyField
            value={form.company_id}
            onChange={(company_id) => setForm({ ...form, company_id })}
            error={errors.company_id}
          />
        ) : null}
        <TextField
          required
          type="date"
          label={t("holiday.day")}
          value={form.day}
          onChange={(e) => setForm({ ...form, day: e.target.value })}
          slotProps={{ inputLabel: { shrink: true } }}
        />
        <TextField
          required
          label={t("holiday.label")}
          value={form.label}
          onChange={(e) => setForm({ ...form, label: e.target.value })}
          error={!!errors.label}
          helperText={errors.label}
        />
      </FormDialog>

      <FormDialog
        open={copying}
        maxWidth="xs"
        title={t("holiday.copyPrevious", { year: year - 1 })}
        onClose={() => setCopying(false)}
        onSubmit={() => copy.mutate()}
        submitLabel={t("common.confirm")}
        busy={copy.isPending}
        error={copy.error}
      >
        <Typography>{t("holiday.copyConfirm", { from: year - 1, to: year })}</Typography>
      </FormDialog>
    </>
  );
}
