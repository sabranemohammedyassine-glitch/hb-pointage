import DownloadIcon from "@mui/icons-material/Download";
import {
  Alert,
  Button,
  FormControl,
  FormControlLabel,
  FormLabel,
  Paper,
  Radio,
  RadioGroup,
  Stack,
  Typography,
} from "@mui/material";
import { useMutation } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { errorMessage } from "../../components/errors";
import { useNotify } from "../../components/Notifier";
import { PageHeader } from "../../components/PageHeader";
import { ReportFilterBar } from "../../components/ReportFilterBar";
import { monthOf, useReportFilters } from "../../components/reportFilters";
import { todayIso } from "../org/api";
import { downloadReport, type ExportFormat, type ReportKind, saveBlob } from "./api";

/** Report builder: daily or monthly, PDF / XLSX / CSV, with filters (DE-WEB-10). */
export function ExportsPage() {
  const { t } = useTranslation();
  const notify = useNotify();
  const [filters, setFilters] = useReportFilters(monthOf(todayIso()));
  const [report, setReport] = useState<ReportKind>("monthly");
  const [format, setFormat] = useState<ExportFormat>("xlsx");
  const download = useMutation({
    mutationFn: () => downloadReport(report, format, filters),
    onSuccess: ({ blob, filename }) => {
      saveBlob(blob, filename);
      notify(t("exports.ready", { name: filename }));
    },
  });
  const missingPeriod = !filters.date_from || !filters.date_to;

  return (
    <>
      <PageHeader title={t("exports.title")}>
        <ReportFilterBar
          value={filters}
          onChange={setFilters}
          required={["date_from", "date_to"]}
        />
      </PageHeader>
      <Paper variant="outlined" sx={{ p: 2, maxWidth: 720 }}>
        <Stack spacing={2}>
          <FormControl>
            <FormLabel>{t("exports.report")}</FormLabel>
            <RadioGroup value={report} onChange={(e) => setReport(e.target.value as ReportKind)}>
              <FormControlLabel value="daily" control={<Radio />} label={t("exports.daily")} />
              <FormControlLabel value="monthly" control={<Radio />} label={t("exports.monthly")} />
            </RadioGroup>
          </FormControl>
          <FormControl>
            <FormLabel>{t("exports.format")}</FormLabel>
            <RadioGroup
              row
              value={format}
              onChange={(e) => setFormat(e.target.value as ExportFormat)}
            >
              <FormControlLabel value="xlsx" control={<Radio />} label="Excel (XLSX)" />
              <FormControlLabel value="pdf" control={<Radio />} label="PDF" />
              <FormControlLabel value="csv" control={<Radio />} label="CSV" />
            </RadioGroup>
          </FormControl>
          <Typography variant="body2" color="text.secondary">
            {t("exports.help")} {t("exports.retainedNote")}
          </Typography>
          {missingPeriod ? <Alert severity="warning">{t("exports.periodRequired")}</Alert> : null}
          {download.error ? (
            <Alert severity="error">{errorMessage(download.error, t)}</Alert>
          ) : null}
          <div>
            <Button
              variant="contained"
              startIcon={<DownloadIcon />}
              disabled={missingPeriod || download.isPending}
              onClick={() => download.mutate()}
            >
              {t("exports.download")}
            </Button>
          </div>
        </Stack>
      </Paper>
    </>
  );
}
