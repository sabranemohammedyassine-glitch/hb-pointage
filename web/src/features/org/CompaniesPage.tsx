import AddIcon from "@mui/icons-material/Add";
import { Button, FormControlLabel, Switch, TextField } from "@mui/material";
import type { GridColDef } from "@mui/x-data-grid";
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { ActiveChip } from "../../components/ActiveChip";
import { ActiveToggle } from "../../components/ActiveToggle";
import { fieldErrors } from "../../components/errors";
import { FormDialog } from "../../components/FormDialog";
import { useNotify } from "../../components/Notifier";
import { PageHeader } from "../../components/PageHeader";
import { DEFAULT_PAGINATION, pageQuery, ResourceTable } from "../../components/ResourceTable";
import { useAuth } from "../../auth/useAuth";
import {
  createCompany,
  keys,
  listCompanies,
  setCompanyActive,
  updateCompany,
  type Company,
} from "./api";

interface FormState {
  name: string;
  ice: string;
  rc: string;
  timezone: string;
}

const EMPTY: FormState = { name: "", ice: "", rc: "", timezone: "Africa/Casablanca" };

/** FR-ORG-01: companies (write access for the Super-Admin only). */
export function CompaniesPage() {
  const { t } = useTranslation();
  const { hasRole } = useAuth();
  const canWrite = hasRole("SUPER_ADMIN");
  const qc = useQueryClient();
  const notify = useNotify();
  const [pagination, setPagination] = useState(DEFAULT_PAGINATION);
  const [q, setQ] = useState("");
  const [showInactive, setShowInactive] = useState(false);
  const [editing, setEditing] = useState<Company | "new" | null>(null);
  const [form, setForm] = useState<FormState>(EMPTY);

  const query = useQuery({
    queryKey: [...keys.companies, pagination, q, showInactive],
    queryFn: () =>
      listCompanies({ ...pageQuery(pagination), q, active: showInactive ? undefined : true }),
    placeholderData: keepPreviousData,
  });

  const save = useMutation({
    mutationFn: () => {
      const body = {
        name: form.name,
        ice: form.ice || null,
        rc: form.rc || null,
        timezone: form.timezone,
      };
      return editing === "new" ? createCompany(body) : updateCompany((editing as Company).id, body);
    },
    onSuccess: () => {
      setEditing(null);
      notify(t("common.saved"));
      void qc.invalidateQueries({ queryKey: keys.companies });
    },
  });

  const open = (c: Company | "new") => {
    save.reset();
    setForm(
      c === "new"
        ? EMPTY
        : { name: c.name, ice: c.ice ?? "", rc: c.rc ?? "", timezone: c.timezone },
    );
    setEditing(c);
  };
  const errors = fieldErrors(save.error);

  const columns: GridColDef<Company>[] = [
    { field: "name", headerName: t("company.name"), flex: 2, minWidth: 180 },
    { field: "ice", headerName: t("company.ice"), flex: 1, minWidth: 120 },
    { field: "timezone", headerName: t("company.timezone"), flex: 1, minWidth: 150 },
    {
      field: "active",
      headerName: t("common.status"),
      width: 110,
      renderCell: (p) => <ActiveChip active={p.row.active} />,
    },
    {
      field: "actions",
      headerName: t("common.actions"),
      width: 220,
      sortable: false,
      renderCell: (p) =>
        canWrite ? (
          <>
            <Button size="small" onClick={() => open(p.row)}>
              {t("common.edit")}
            </Button>
            <ActiveToggle
              name={p.row.name}
              active={p.row.active}
              onToggle={(a) => setCompanyActive(p.row.id, a)}
              onDone={() => void qc.invalidateQueries({ queryKey: keys.companies })}
            />
          </>
        ) : null,
    },
  ];

  return (
    <>
      <PageHeader
        title={t("company.title")}
        actions={
          canWrite ? (
            <Button variant="contained" startIcon={<AddIcon />} onClick={() => open("new")}>
              {t("company.new")}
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
      />

      <FormDialog
        open={editing !== null}
        title={editing === "new" ? t("company.new") : t("common.edit")}
        onClose={() => setEditing(null)}
        onSubmit={() => save.mutate()}
        busy={save.isPending}
        error={save.error}
      >
        <TextField
          required
          autoFocus
          label={t("company.name")}
          value={form.name}
          onChange={(e) => setForm({ ...form, name: e.target.value })}
          error={!!errors.name}
          helperText={errors.name}
        />
        <TextField
          label={t("company.ice")}
          value={form.ice}
          onChange={(e) => setForm({ ...form, ice: e.target.value })}
        />
        <TextField
          label={t("company.rc")}
          value={form.rc}
          onChange={(e) => setForm({ ...form, rc: e.target.value })}
        />
        <TextField
          label={t("company.timezone")}
          value={form.timezone}
          onChange={(e) => setForm({ ...form, timezone: e.target.value })}
          error={!!errors.timezone}
          helperText={errors.timezone ?? "IANA, ex. Africa/Casablanca"}
        />
      </FormDialog>
    </>
  );
}
