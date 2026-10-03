import AddIcon from "@mui/icons-material/Add";
import { Button, FormControlLabel, MenuItem, Switch, TextField } from "@mui/material";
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
import { allActiveSites, createTeam, keys, listTeams, type Team } from "./api";
import { CompanyField } from "./CompanyField";

/** FR-ORG-06: shift teams. */
export function TeamsPage() {
  const { t } = useTranslation();
  const { hasRole } = useAuth();
  const canWrite = hasRole("SUPER_ADMIN", "COMPANY_ADMIN");
  const qc = useQueryClient();
  const notify = useNotify();
  const navigate = useNavigate();
  const [pagination, setPagination] = useState(DEFAULT_PAGINATION);
  const [showInactive, setShowInactive] = useState(false);
  const [creating, setCreating] = useState(false);
  const [form, setForm] = useState({
    company_id: "" as number | "",
    name: "",
    site_id: "" as number | "",
  });

  const sites = useQuery({
    queryKey: [...keys.sites, "options", form.company_id],
    queryFn: () => allActiveSites(form.company_id || undefined),
  });
  const siteName = new Map((sites.data ?? []).map((s) => [s.id, s.name]));
  const query = useQuery({
    queryKey: [...keys.teams, pagination, showInactive],
    queryFn: () => listTeams({ ...pageQuery(pagination), active: showInactive ? undefined : true }),
    placeholderData: keepPreviousData,
  });
  const create = useMutation({
    mutationFn: () =>
      createTeam({
        name: form.name,
        company_id: form.company_id || null,
        site_id: form.site_id || null,
      }),
    onSuccess: (team) => {
      setCreating(false);
      notify(t("common.saved"));
      void qc.invalidateQueries({ queryKey: keys.teams });
      navigate(`/teams/${team.id}`);
    },
  });
  const errors = fieldErrors(create.error);

  const columns: GridColDef<Team>[] = [
    { field: "name", headerName: t("team.name"), flex: 2, minWidth: 180 },
    {
      field: "site_id",
      headerName: t("team.site"),
      flex: 1,
      minWidth: 150,
      valueGetter: (_v, row) =>
        row.site_id ? (siteName.get(row.site_id) ?? `#${row.site_id}`) : t("common.none"),
    },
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
        title={t("team.title")}
        actions={
          canWrite ? (
            <Button
              variant="contained"
              startIcon={<AddIcon />}
              onClick={() => {
                create.reset();
                setForm({ company_id: "", name: "", site_id: "" });
                setCreating(true);
              }}
            >
              {t("team.new")}
            </Button>
          ) : null
        }
      >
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
        onRowClick={(row) => navigate(`/teams/${row.id}`)}
      />

      <FormDialog
        open={creating}
        title={t("team.new")}
        onClose={() => setCreating(false)}
        onSubmit={() => create.mutate()}
        busy={create.isPending}
        error={create.error}
        submitLabel={t("common.create")}
      >
        <CompanyField
          value={form.company_id}
          onChange={(company_id) => setForm({ ...form, company_id, site_id: "" })}
          error={errors.company_id}
        />
        <TextField
          required
          autoFocus
          label={t("team.name")}
          value={form.name}
          onChange={(e) => setForm({ ...form, name: e.target.value })}
          error={!!errors.name}
          helperText={errors.name}
        />
        <TextField
          select
          label={t("team.site")}
          value={form.site_id}
          onChange={(e) =>
            setForm({ ...form, site_id: e.target.value === "" ? "" : Number(e.target.value) })
          }
        >
          <MenuItem value="">{t("common.none")}</MenuItem>
          {(sites.data ?? []).map((s) => (
            <MenuItem key={s.id} value={s.id}>
              {s.name}
            </MenuItem>
          ))}
        </TextField>
      </FormDialog>
    </>
  );
}
