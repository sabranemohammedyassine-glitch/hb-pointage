import RefreshIcon from "@mui/icons-material/Refresh";
import { Button, MenuItem, TextField } from "@mui/material";
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { useAuth } from "../../auth/useAuth";
import { errorMessage } from "../../components/errors";
import { useNotify } from "../../components/Notifier";
import { PageHeader } from "../../components/PageHeader";
import { ReportFilterBar } from "../../components/ReportFilterBar";
import { useReportFilters } from "../../components/reportFilters";
import { DEFAULT_PAGINATION, pageQuery, ResourceTable } from "../../components/ResourceTable";
import { todayIso } from "../org/api";
import { addDays } from "../planning/api";
import { DAY_STATUSES, type DayStatus, keys, listAttendanceDays, recalculate } from "./api";
import { dayColumns } from "./columns";
import { DayDrawer } from "./DayDrawer";
import { PeriodLockButton } from "./PeriodLockButton";

/** Daily grid with the SRS §4.13 columns, filters, day detail and period lock (DE-WEB-07). */
export function AttendanceDaysPage() {
  const { t } = useTranslation();
  const { hasRole } = useAuth();
  const isHr = hasRole("SUPER_ADMIN", "COMPANY_ADMIN", "HR");
  const isSuperAdmin = hasRole("SUPER_ADMIN");
  const qc = useQueryClient();
  const notify = useNotify();
  const [pagination, setPagination] = useState(DEFAULT_PAGINATION);
  const [filters, setFilters] = useReportFilters({
    date_from: addDays(todayIso(), -6),
    date_to: todayIso(),
  });
  const [status, setStatus] = useState<DayStatus | "">("");
  const [dayId, setDayId] = useState<number | null>(null);

  const query = useQuery({
    queryKey: [...keys.days, pagination, filters, status],
    queryFn: () =>
      listAttendanceDays({ ...pageQuery(pagination), ...filters, status: status || undefined }),
    placeholderData: keepPreviousData,
  });
  const recalc = useMutation({
    mutationFn: () =>
      recalculate({
        date_from: filters.date_from ?? todayIso(),
        date_to: filters.date_to ?? todayIso(),
        company_id: filters.company_id,
        employee_ids: filters.employee_id ? [filters.employee_id] : undefined,
      }),
    onSuccess: (r) => notify(t("attendance.queued", { count: r.queued })),
    onError: (e) => notify(errorMessage(e, t), "error"),
    onSettled: () => void qc.invalidateQueries({ queryKey: keys.days }),
  });
  const month = (filters.date_from ?? todayIso()).slice(0, 7);

  return (
    <>
      <PageHeader
        title={t("attendance.title")}
        actions={
          isHr && (!isSuperAdmin || filters.company_id) ? (
            <>
              <PeriodLockButton month={month} companyId={filters.company_id} />
              <Button
                startIcon={<RefreshIcon />}
                onClick={() => recalc.mutate()}
                disabled={recalc.isPending}
              >
                {t("attendance.recalculate")}
              </Button>
            </>
          ) : null
        }
      >
        <ReportFilterBar
          value={filters}
          onChange={(f) => {
            setFilters(f);
            setPagination(DEFAULT_PAGINATION);
          }}
        />
        <TextField
          select
          size="small"
          label={t("common.status")}
          value={status}
          onChange={(e) => setStatus(e.target.value as DayStatus | "")}
          sx={{ minWidth: 170 }}
        >
          <MenuItem value="">{t("common.all")}</MenuItem>
          {DAY_STATUSES.map((s) => (
            <MenuItem key={s} value={s}>
              {t(`attendance.statuses.${s}`)}
            </MenuItem>
          ))}
        </TextField>
      </PageHeader>
      <ResourceTable
        rows={query.data?.items ?? []}
        total={query.data?.total ?? 0}
        loading={query.isFetching}
        error={query.error}
        columns={dayColumns(t)}
        pagination={pagination}
        onPaginationChange={setPagination}
        onRowClick={(row) => setDayId(row.id)}
      />
      <DayDrawer dayId={dayId} onClose={() => setDayId(null)} />
    </>
  );
}
