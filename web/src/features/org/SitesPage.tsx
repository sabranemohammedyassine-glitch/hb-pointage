import AddIcon from "@mui/icons-material/Add";
import { Button, FormControlLabel, Switch, TextField } from "@mui/material";
import type { GridColDef } from "@mui/x-data-grid";
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { useAuth } from "../../auth/useAuth";
import { ActiveChip } from "../../components/ActiveChip";
import { ActiveToggle } from "../../components/ActiveToggle";
import { fieldErrors } from "../../components/errors";
import { FormDialog } from "../../components/FormDialog";
import { useNotify } from "../../components/Notifier";
import { PageHeader } from "../../components/PageHeader";
import { DEFAULT_PAGINATION, pageQuery, ResourceTable } from "../../components/ResourceTable";
import { createSite, keys, listSites, setSiteActive, updateSite, type Site } from "./api";
import { EMPTY_SITE, siteBody, SiteForm, type SiteFormState } from "./SiteForm";

/** FR-ORG-02: sites with their GPS geofence. */
export function SitesPage() {
  const { t } = useTranslation();
  const { hasRole } = useAuth();
  const canWrite = hasRole("SUPER_ADMIN", "COMPANY_ADMIN");
  const isSuperAdmin = hasRole("SUPER_ADMIN");
  const qc = useQueryClient();
  const notify = useNotify();
  const [pagination, setPagination] = useState(DEFAULT_PAGINATION);
  const [q, setQ] = useState("");
  const [showInactive, setShowInactive] = useState(false);
  const [editing, setEditing] = useState<Site | "new" | null>(null);
  const [form, setForm] = useState<SiteFormState>(EMPTY_SITE);

  const query = useQuery({
    queryKey: [...keys.sites, pagination, q, showInactive],
    queryFn: () =>
      listSites({ ...pageQuery(pagination), q, active: showInactive ? undefined : true }),
    placeholderData: keepPreviousData,
  });

  const save = useMutation({
    mutationFn: () =>
      editing === "new"
        ? createSite({ ...siteBody(form), company_id: form.company_id || null })
        : updateSite((editing as Site).id, siteBody(form)),
    onSuccess: () => {
      setEditing(null);
      notify(t("common.saved"));
      void qc.invalidateQueries({ queryKey: keys.sites });
    },
  });

  const open = (s: Site | "new") => {
    save.reset();
    setForm(
      s === "new"
        ? EMPTY_SITE
        : {
            company_id: s.company_id,
            name: s.name,
            city: s.city ?? "",
            address: s.address ?? "",
            site_type: s.site_type,
            lat: String(s.lat),
            lng: String(s.lng),
            radius_m: String(s.radius_m),
            timezone: s.timezone,
            out_of_zone_policy: s.out_of_zone_policy ?? "",
          },
    );
    setEditing(s);
  };

  const columns: GridColDef<Site>[] = [
    { field: "name", headerName: t("site.name"), flex: 2, minWidth: 170 },
    { field: "city", headerName: t("site.city"), flex: 1, minWidth: 110 },
    {
      field: "site_type",
      headerName: t("site.type"),
      flex: 1,
      minWidth: 150,
      valueGetter: (_v, row) => t(`site.types.${row.site_type}`),
    },
    { field: "radius_m", headerName: t("site.radius"), width: 130, type: "number" },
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
      renderCell: (p) => (
        <>
          <Button size="small" onClick={() => open(p.row)}>
            {canWrite ? t("common.edit") : t("common.details")}
          </Button>
          {canWrite ? (
            <ActiveToggle
              name={p.row.name}
              active={p.row.active}
              onToggle={(a) => setSiteActive(p.row.id, a)}
              onDone={() => void qc.invalidateQueries({ queryKey: keys.sites })}
            />
          ) : null}
        </>
      ),
    },
  ];

  return (
    <>
      <PageHeader
        title={t("site.title")}
        actions={
          canWrite ? (
            <Button variant="contained" startIcon={<AddIcon />} onClick={() => open("new")}>
              {t("site.new")}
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
        maxWidth="md"
        title={editing === "new" ? t("site.new") : (editing?.name ?? "")}
        onClose={() => setEditing(null)}
        onSubmit={() => (canWrite ? save.mutate() : setEditing(null))}
        submitLabel={canWrite ? undefined : t("common.close")}
        busy={save.isPending}
        error={save.error}
      >
        <fieldset
          disabled={!canWrite}
          style={{ border: 0, padding: 0, margin: 0, display: "contents" }}
        >
          <SiteForm
            value={form}
            onChange={setForm}
            errors={fieldErrors(save.error)}
            showCompany={isSuperAdmin && editing === "new"}
          />
        </fieldset>
      </FormDialog>
    </>
  );
}
