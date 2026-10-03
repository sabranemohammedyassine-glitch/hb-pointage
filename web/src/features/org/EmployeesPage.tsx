import AddIcon from "@mui/icons-material/Add";
import { Button, FormControlLabel, MenuItem, Stack, Switch, TextField } from "@mui/material";
import type { GridColDef } from "@mui/x-data-grid";
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router-dom";

import { useAuth } from "../../auth/useAuth";
import { ActiveChip } from "../../components/ActiveChip";
import { fieldErrors } from "../../components/errors";
import { FormDialog } from "../../components/FormDialog";
import { useNotify } from "../../components/Notifier";
import { PageHeader } from "../../components/PageHeader";
import { DEFAULT_PAGINATION, pageQuery, ResourceTable } from "../../components/ResourceTable";
import { allActiveSites, createEmployee, keys, listEmployees, type Employee } from "./api";
import { CompanyField } from "./CompanyField";
import { CredentialsDialog } from "./CredentialsDialog";
import {
  EMPTY_EMPLOYEE,
  employeeBody,
  EmployeeFields,
  type EmployeeFieldsState,
} from "./EmployeeFields";

interface CreateState extends EmployeeFieldsState {
  company_id: number | "";
  pin: string;
  principal_site_id: number | "";
  principal_from: string;
}

const EMPTY: CreateState = {
  ...EMPTY_EMPLOYEE,
  company_id: "",
  pin: "",
  principal_site_id: "",
  principal_from: "",
};

/** FR-ORG-03: employee list and creation (with principal site and mobile access). */
export function EmployeesPage() {
  const { t } = useTranslation();
  const { hasRole } = useAuth();
  const canWrite = hasRole("SUPER_ADMIN", "COMPANY_ADMIN", "HR");
  const qc = useQueryClient();
  const notify = useNotify();
  const navigate = useNavigate();
  const [pagination, setPagination] = useState(DEFAULT_PAGINATION);
  const [q, setQ] = useState("");
  const [siteId, setSiteId] = useState<number | "">("");
  const [showInactive, setShowInactive] = useState(false);
  const [creating, setCreating] = useState(false);
  const [form, setForm] = useState<CreateState>(EMPTY);
  const [credentials, setCredentials] = useState<{ mobile_login: string; pin: string } | null>(
    null,
  );

  const sites = useQuery({
    queryKey: [...keys.sites, "options", form.company_id],
    queryFn: () => allActiveSites(form.company_id || undefined),
  });
  const query = useQuery({
    queryKey: [...keys.employees, pagination, q, siteId, showInactive],
    queryFn: () =>
      listEmployees({
        ...pageQuery(pagination),
        q,
        site_id: siteId || undefined,
        active: showInactive ? undefined : true,
      }),
    placeholderData: keepPreviousData,
  });

  const create = useMutation({
    mutationFn: () =>
      createEmployee({
        ...employeeBody(form),
        company_id: form.company_id || null,
        pin: form.pin || null,
        principal_site_id: form.principal_site_id || null,
        principal_from: form.principal_from || null,
      }),
    onSuccess: (emp) => {
      setCreating(false);
      notify(t("common.saved"));
      void qc.invalidateQueries({ queryKey: keys.employees });
      if (emp.generated_pin && emp.mobile_login) {
        setCredentials({ mobile_login: emp.mobile_login, pin: emp.generated_pin });
      }
    },
  });
  const errors = fieldErrors(create.error);

  const columns: GridColDef<Employee>[] = [
    { field: "matricule", headerName: t("employee.matricule"), width: 120 },
    {
      field: "name",
      headerName: t("employee.fullName"),
      flex: 2,
      minWidth: 180,
      valueGetter: (_v, row) => `${row.last_name} ${row.first_name}`,
    },
    { field: "job_title", headerName: t("employee.jobTitle"), flex: 1, minWidth: 130 },
    {
      field: "principal_site",
      headerName: t("employee.principalSite"),
      flex: 1,
      minWidth: 150,
      valueGetter: (_v, row) => row.principal_site?.name ?? t("common.none"),
    },
    { field: "mobile_login", headerName: t("employee.mobileLogin"), width: 140 },
    {
      field: "active",
      headerName: t("common.status"),
      width: 110,
      renderCell: (p) => <ActiveChip active={p.row.active} />,
    },
  ];

  return (
    <>
      <PageHeader
        title={t("employee.title")}
        actions={
          canWrite ? (
            <Button
              variant="contained"
              startIcon={<AddIcon />}
              onClick={() => {
                create.reset();
                setForm(EMPTY);
                setCreating(true);
              }}
            >
              {t("employee.new")}
            </Button>
          ) : null
        }
      >
        <TextField
          size="small"
          label={t("common.search")}
          value={q}
          onChange={(e) => setQ(e.target.value)}
        />
        <TextField
          size="small"
          select
          label={t("employee.principalSite")}
          value={siteId}
          sx={{ minWidth: 200 }}
          onChange={(e) => setSiteId(e.target.value === "" ? "" : Number(e.target.value))}
        >
          <MenuItem value="">{t("common.all")}</MenuItem>
          {(sites.data ?? []).map((s) => (
            <MenuItem key={s.id} value={s.id}>
              {s.name}
            </MenuItem>
          ))}
        </TextField>
        <FormControlLabel
          label={t("common.showInactive")}
          control={
            <Switch checked={showInactive} onChange={(e) => setShowInactive(e.target.checked)} />
          }
        />
      </PageHeader>

      <ResourceTable
        rows={query.data?.items ?? []}
        total={query.data?.total ?? 0}
        loading={query.isFetching}
        error={query.error}
        columns={columns}
        pagination={pagination}
        onPaginationChange={setPagination}
        onRowClick={(row) => navigate(`/employees/${row.id}`)}
      />

      <FormDialog
        open={creating}
        maxWidth="md"
        title={t("employee.new")}
        onClose={() => setCreating(false)}
        onSubmit={() => create.mutate()}
        busy={create.isPending}
        error={create.error}
        submitLabel={t("common.create")}
      >
        <CompanyField
          value={form.company_id}
          onChange={(company_id) => setForm({ ...form, company_id, principal_site_id: "" })}
          error={errors.company_id}
        />
        <EmployeeFields
          value={form}
          onChange={(next) => setForm({ ...form, ...next })}
          errors={errors}
        />
        <Stack direction={{ xs: "column", sm: "row" }} gap={2}>
          <TextField
            select
            fullWidth
            label={t("employee.principalSite")}
            value={form.principal_site_id}
            onChange={(e) =>
              setForm({
                ...form,
                principal_site_id: e.target.value === "" ? "" : Number(e.target.value),
              })
            }
          >
            <MenuItem value="">{t("common.none")}</MenuItem>
            {(sites.data ?? []).map((s) => (
              <MenuItem key={s.id} value={s.id}>
                {s.name}
              </MenuItem>
            ))}
          </TextField>
          <TextField
            fullWidth
            type="date"
            label={t("employee.principalFrom")}
            value={form.principal_from}
            disabled={!form.principal_site_id}
            onChange={(e) => setForm({ ...form, principal_from: e.target.value })}
            slotProps={{ inputLabel: { shrink: true } }}
          />
        </Stack>
        <TextField
          label={t("employee.pin")}
          value={form.pin}
          disabled={!form.mobile_login}
          onChange={(e) => setForm({ ...form, pin: e.target.value.replace(/\D/g, "") })}
          error={!!errors.pin}
          helperText={errors.pin}
          slotProps={{ htmlInput: { inputMode: "numeric", maxLength: 12 } }}
        />
      </FormDialog>

      <CredentialsDialog credentials={credentials} onClose={() => setCredentials(null)} />
    </>
  );
}
