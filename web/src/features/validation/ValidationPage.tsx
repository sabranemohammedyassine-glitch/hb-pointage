import { Button, Stack, Tab, Tabs } from "@mui/material";
import type { GridColDef } from "@mui/x-data-grid";
import { keepPreviousData, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { useAuth } from "../../auth/useAuth";
import { useNotify } from "../../components/Notifier";
import { PageHeader } from "../../components/PageHeader";
import { ReportFilterBar } from "../../components/ReportFilterBar";
import { useReportFilters } from "../../components/reportFilters";
import { DEFAULT_PAGINATION, pageQuery, ResourceTable } from "../../components/ResourceTable";
import { keys as dayKeys } from "../attendance/api";
import { DayDrawer } from "../attendance/DayDrawer";
import { frDate } from "../attendance/time";
import { formatMinutes } from "../planning/api";
import { type Decision, keys, listPending, type ValidationRow } from "./api";
import { DecisionDialog } from "./DecisionDialog";

type Row = ValidationRow & { id: number };

/** "Overtime to validate" lists, Manager (level 1) and HR (level 2) (DE-WEB-09). */
export function ValidationPage() {
  const { t } = useTranslation();
  const { hasRole } = useAuth();
  const isHr = hasRole("SUPER_ADMIN", "COMPANY_ADMIN", "HR");
  const isManager = hasRole("MANAGER");
  const levels: (1 | 2)[] = [
    ...(isManager && !isHr ? [1 as const] : []),
    ...(isHr ? [2 as const] : []),
  ];
  const [level, setLevel] = useState<1 | 2>(levels[0] ?? 1);
  const [filters, setFilters] = useReportFilters();
  const [pagination, setPagination] = useState(DEFAULT_PAGINATION);
  const [deciding, setDeciding] = useState<{ row: ValidationRow; decision: Decision } | null>(null);
  const [dayId, setDayId] = useState<number | null>(null);
  const qc = useQueryClient();
  const notify = useNotify();

  const query = useQuery({
    queryKey: [...keys.pending, level, pagination, filters],
    queryFn: () => listPending({ ...pageQuery(pagination), ...filters, level }),
    placeholderData: keepPreviousData,
  });

  const columns: GridColDef<Row>[] = [
    {
      field: "date",
      headerName: t("attendance.date"),
      width: 100,
      valueGetter: (_v, row) => frDate(row.day.work_date),
    },
    {
      field: "employee",
      headerName: t("attendance.employee"),
      flex: 1,
      minWidth: 180,
      valueGetter: (_v, row) => `${row.day.matricule} — ${row.day.employee_name}`,
    },
    {
      field: "candidate",
      headerName: t("validation.candidate"),
      width: 120,
      valueGetter: (_v, row) => formatMinutes(row.day.ot_candidate_min),
    },
    {
      field: "categories",
      headerName: t("validation.categories"),
      flex: 1,
      minWidth: 170,
      sortable: false,
      valueGetter: (_v, row) =>
        Object.entries(row.day.ot_by_category)
          .map(([code, m]) => `${code} ${formatMinutes(m)}`)
          .join(", "),
    },
    {
      field: "manager",
      headerName: t("validation.managerDecision"),
      flex: 1,
      minWidth: 170,
      sortable: false,
      valueGetter: (_v, row) =>
        row.manager_decision
          ? `${t(`validation.decisions.${row.manager_decision.decision}`)} ${formatMinutes(row.manager_decision.minutes)}${row.manager_decision.comment ? ` · ${row.manager_decision.comment}` : ""}`
          : "",
    },
    {
      field: "actions",
      headerName: t("common.actions"),
      width: 290,
      sortable: false,
      renderCell: (p) => (
        <Stack direction="row" gap={0.5} alignItems="center" sx={{ height: "100%" }}>
          {(["APPROVE", "ADJUST", "REJECT"] as Decision[]).map((d) => (
            <Button
              key={d}
              size="small"
              color={d === "REJECT" ? "error" : d === "APPROVE" ? "success" : "primary"}
              onClick={(e) => {
                e.stopPropagation();
                setDeciding({ row: p.row, decision: d });
              }}
            >
              {t(`validation.${d.toLowerCase()}`)}
            </Button>
          ))}
        </Stack>
      ),
    },
  ];

  return (
    <>
      <PageHeader title={t("validation.title")}>
        <ReportFilterBar value={filters} onChange={setFilters} />
      </PageHeader>
      {levels.length > 1 ? (
        <Tabs value={level} onChange={(_e, v: 1 | 2) => setLevel(v)} sx={{ mb: 2 }}>
          {levels.map((l) => (
            <Tab key={l} value={l} label={t(l === 1 ? "validation.level1" : "validation.level2")} />
          ))}
        </Tabs>
      ) : null}
      <ResourceTable
        rows={(query.data?.items ?? []).map((r) => ({ ...r, id: r.day.id }))}
        total={query.data?.total ?? 0}
        loading={query.isFetching}
        error={query.error}
        columns={columns}
        pagination={pagination}
        onPaginationChange={setPagination}
        onRowClick={(row) => setDayId(row.day.id)}
      />
      <DecisionDialog
        row={deciding?.row ?? null}
        decision={deciding?.decision ?? "APPROVE"}
        level={level}
        onClose={() => setDeciding(null)}
        onDone={() => {
          notify(t("validation.done"));
          setDeciding(null);
          void qc.invalidateQueries({ queryKey: keys.pending });
          void qc.invalidateQueries({ queryKey: dayKeys.days });
        }}
      />
      <DayDrawer dayId={dayId} onClose={() => setDayId(null)} />
    </>
  );
}
