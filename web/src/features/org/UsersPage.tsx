import AddIcon from "@mui/icons-material/Add";
import {
  Autocomplete,
  Button,
  Checkbox,
  Chip,
  FormControlLabel,
  FormGroup,
  FormLabel,
  Stack,
  Switch,
  TextField,
  Typography,
} from "@mui/material";
import type { GridColDef } from "@mui/x-data-grid";
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import type { Role } from "../../auth/AuthProvider";
import { useAuth } from "../../auth/useAuth";
import { ActiveChip } from "../../components/ActiveChip";
import { ActiveToggle } from "../../components/ActiveToggle";
import { fieldErrors } from "../../components/errors";
import { FormDialog } from "../../components/FormDialog";
import { useNotify } from "../../components/Notifier";
import { PageHeader } from "../../components/PageHeader";
import { DEFAULT_PAGINATION, pageQuery, ResourceTable } from "../../components/ResourceTable";
import {
  allActiveSites,
  allActiveTeams,
  createUser,
  keys,
  listScopes,
  listUsers,
  replaceScopes,
  setUserActive,
  updateUser,
  type Site,
  type Team,
  type User,
} from "./api";
import { CompanyField } from "./CompanyField";

const COMPANY_ROLES: Role[] = ["COMPANY_ADMIN", "HR", "MANAGER"];

interface FormState {
  company_id: number | "";
  email: string;
  full_name: string;
  password: string;
  roles: Role[];
}

/** User accounts and roles (FR-AUT-03) and manager scopes (FR-ORG-07). */
export function UsersPage() {
  const { t } = useTranslation();
  const { me, hasRole } = useAuth();
  const isSuperAdmin = hasRole("SUPER_ADMIN");
  const qc = useQueryClient();
  const notify = useNotify();
  const [pagination, setPagination] = useState(DEFAULT_PAGINATION);
  const [q, setQ] = useState("");
  const [showInactive, setShowInactive] = useState(false);
  const [editing, setEditing] = useState<User | "new" | null>(null);
  const [form, setForm] = useState<FormState>({
    company_id: "",
    email: "",
    full_name: "",
    password: "",
    roles: ["HR"],
  });
  const [scopeUser, setScopeUser] = useState<User | null>(null);

  const query = useQuery({
    queryKey: [...keys.users, pagination, q, showInactive],
    queryFn: () =>
      listUsers({ ...pageQuery(pagination), q, active: showInactive ? undefined : true }),
    placeholderData: keepPreviousData,
  });
  const save = useMutation({
    mutationFn: () =>
      editing === "new"
        ? createUser({
            email: form.email,
            full_name: form.full_name,
            password: form.password,
            roles: form.roles,
            company_id: form.company_id || null,
          })
        : updateUser((editing as User).id, {
            full_name: form.full_name,
            roles: form.roles,
            ...(form.password ? { password: form.password } : {}),
          }),
    onSuccess: (user) => {
      setEditing(null);
      notify(t("common.saved"));
      void qc.invalidateQueries({ queryKey: keys.users });
      if (user.roles.includes("MANAGER")) setScopeUser(user);
    },
  });
  const errors = fieldErrors(save.error);

  const open = (u: User | "new") => {
    save.reset();
    setForm(
      u === "new"
        ? { company_id: "", email: "", full_name: "", password: "", roles: ["HR"] }
        : {
            company_id: u.company_id ?? "",
            email: u.email,
            full_name: u.full_name,
            password: "",
            roles: u.roles as Role[],
          },
    );
    setEditing(u);
  };
  const toggleRole = (role: Role, on: boolean) =>
    setForm({ ...form, roles: on ? [...form.roles, role] : form.roles.filter((r) => r !== role) });

  const columns: GridColDef<User>[] = [
    { field: "full_name", headerName: t("user.fullName"), flex: 1, minWidth: 160 },
    { field: "email", headerName: t("user.email"), flex: 1, minWidth: 200 },
    {
      field: "roles",
      headerName: t("user.roles"),
      flex: 1,
      minWidth: 200,
      sortable: false,
      renderCell: (p) => (
        <Stack direction="row" gap={0.5} alignItems="center" height="100%">
          {p.row.roles.map((r) => (
            <Chip key={r} size="small" label={t(`roles.${r}`)} />
          ))}
        </Stack>
      ),
    },
    {
      field: "active",
      headerName: t("common.status"),
      width: 110,
      renderCell: (p) => <ActiveChip active={p.row.active} />,
    },
    {
      field: "actions",
      headerName: t("common.actions"),
      width: 300,
      sortable: false,
      renderCell: (p) => (
        <>
          <Button size="small" onClick={() => open(p.row)}>
            {t("common.edit")}
          </Button>
          {p.row.roles.includes("MANAGER") ? (
            <Button size="small" onClick={() => setScopeUser(p.row)}>
              {t("user.editScopes")}
            </Button>
          ) : null}
          <ActiveToggle
            name={p.row.full_name}
            active={p.row.active}
            disabled={p.row.id === me?.id}
            onToggle={(a) => setUserActive(p.row.id, a)}
            onDone={() => void qc.invalidateQueries({ queryKey: keys.users })}
          />
        </>
      ),
    },
  ];

  return (
    <>
      <PageHeader
        title={t("user.title")}
        actions={
          <Button variant="contained" startIcon={<AddIcon />} onClick={() => open("new")}>
            {t("user.new")}
          </Button>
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
        title={editing === "new" ? t("user.new") : (editing?.email ?? "")}
        onClose={() => setEditing(null)}
        onSubmit={() => save.mutate()}
        busy={save.isPending}
        error={save.error}
      >
        {editing === "new" && isSuperAdmin ? (
          <CompanyField
            value={form.company_id}
            onChange={(company_id) => setForm({ ...form, company_id })}
            error={errors.company_id}
          />
        ) : null}
        {editing === "new" ? (
          <TextField
            required
            type="email"
            label={t("user.email")}
            value={form.email}
            onChange={(e) => setForm({ ...form, email: e.target.value })}
            error={!!errors.email}
            helperText={errors.email}
          />
        ) : null}
        <TextField
          required
          label={t("user.fullName")}
          value={form.full_name}
          onChange={(e) => setForm({ ...form, full_name: e.target.value })}
          error={!!errors.full_name}
          helperText={errors.full_name}
        />
        <TextField
          type="password"
          required={editing === "new"}
          autoComplete="new-password"
          label={editing === "new" ? t("user.password") : t("user.newPassword")}
          value={form.password}
          onChange={(e) => setForm({ ...form, password: e.target.value })}
          error={!!errors.password}
          helperText={errors.password}
        />
        <div>
          <FormLabel>{t("user.roles")}</FormLabel>
          <FormGroup row>
            {COMPANY_ROLES.map((role) => (
              <FormControlLabel
                key={role}
                label={t(`roles.${role}`)}
                control={
                  <Checkbox
                    checked={form.roles.includes(role)}
                    onChange={(e) => toggleRole(role, e.target.checked)}
                  />
                }
              />
            ))}
          </FormGroup>
          {errors.roles ? (
            <Typography color="error" variant="caption">
              {errors.roles}
            </Typography>
          ) : null}
        </div>
      </FormDialog>

      {scopeUser ? <ScopesDialog user={scopeUser} onClose={() => setScopeUser(null)} /> : null}
    </>
  );
}

function ScopesDialog({ user, onClose }: { user: User; onClose: () => void }) {
  const { t } = useTranslation();
  const notify = useNotify();
  const qc = useQueryClient();
  const [sites, setSites] = useState<Site[] | null>(null);
  const [teams, setTeams] = useState<Team[] | null>(null);

  const current = useQuery({ queryKey: keys.scopes(user.id), queryFn: () => listScopes(user.id) });
  const siteOptions = useQuery({
    queryKey: [...keys.sites, "options", user.company_id],
    queryFn: () => allActiveSites(user.company_id ?? undefined),
  });
  const teamOptions = useQuery({
    queryKey: [...keys.teams, "options", user.company_id],
    queryFn: () => allActiveTeams(user.company_id ?? undefined),
  });

  // Until the user edits a field, show the saved scope.
  const selectedSites =
    sites ??
    (siteOptions.data ?? []).filter((s) =>
      current.data?.some((c) => c.scope_type === "SITE" && c.scope_id === s.id),
    );
  const selectedTeams =
    teams ??
    (teamOptions.data ?? []).filter((tm) =>
      current.data?.some((c) => c.scope_type === "TEAM" && c.scope_id === tm.id),
    );

  const save = useMutation({
    mutationFn: () =>
      replaceScopes(user.id, [
        ...selectedSites.map((s) => ({ scope_type: "SITE" as const, scope_id: s.id })),
        ...selectedTeams.map((tm) => ({ scope_type: "TEAM" as const, scope_id: tm.id })),
      ]),
    onSuccess: () => {
      notify(t("common.saved"));
      void qc.invalidateQueries({ queryKey: keys.scopes(user.id) });
      onClose();
    },
  });

  return (
    <FormDialog
      open
      title={`${t("user.scopes")} — ${user.full_name}`}
      onClose={onClose}
      onSubmit={() => save.mutate()}
      busy={save.isPending}
      error={save.error}
    >
      <Typography variant="body2" color="text.secondary">
        {t("user.scopeHelp")}
      </Typography>
      <Autocomplete
        multiple
        options={siteOptions.data ?? []}
        value={selectedSites}
        onChange={(_e, v) => setSites(v)}
        getOptionLabel={(s) => s.name}
        isOptionEqualToValue={(a, b) => a.id === b.id}
        renderInput={(params) => <TextField {...params} label={t("user.scopeSites")} />}
      />
      <Autocomplete
        multiple
        options={teamOptions.data ?? []}
        value={selectedTeams}
        onChange={(_e, v) => setTeams(v)}
        getOptionLabel={(tm) => tm.name}
        isOptionEqualToValue={(a, b) => a.id === b.id}
        renderInput={(params) => <TextField {...params} label={t("user.scopeTeams")} />}
      />
    </FormDialog>
  );
}
