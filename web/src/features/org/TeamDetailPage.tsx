import AddIcon from "@mui/icons-material/Add";
import ArrowBackIcon from "@mui/icons-material/ArrowBack";
import {
  Alert,
  Autocomplete,
  Box,
  Button,
  CircularProgress,
  MenuItem,
  Paper,
  Stack,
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
import { Link as RouterLink, useParams } from "react-router-dom";

import { useAuth } from "../../auth/useAuth";
import { ActiveChip } from "../../components/ActiveChip";
import { ActiveToggle } from "../../components/ActiveToggle";
import { errorMessage } from "../../components/errors";
import { FormDialog } from "../../components/FormDialog";
import { useNotify } from "../../components/Notifier";
import {
  addMember,
  allActiveSites,
  endMember,
  getTeam,
  keys,
  listEmployees,
  listMembers,
  setTeamActive,
  todayIso,
  updateTeam,
  type Employee,
  type Member,
} from "./api";

export function TeamDetailPage() {
  const { t } = useTranslation();
  const id = Number(useParams().teamId);
  const { hasRole } = useAuth();
  const canWrite = hasRole("SUPER_ADMIN", "COMPANY_ADMIN");
  const qc = useQueryClient();
  const notify = useNotify();
  const [editing, setEditing] = useState(false);
  const [form, setForm] = useState({ name: "", site_id: "" as number | "" });
  const [adding, setAdding] = useState(false);
  const [employee, setEmployee] = useState<Employee | null>(null);
  const [search, setSearch] = useState("");
  const [from, setFrom] = useState(todayIso());
  const [ending, setEnding] = useState<Member | null>(null);
  const [endDate, setEndDate] = useState(todayIso());

  const team = useQuery({ queryKey: keys.team(id), queryFn: () => getTeam(id) });
  const members = useQuery({ queryKey: keys.members(id), queryFn: () => listMembers(id) });
  const sites = useQuery({
    queryKey: [...keys.sites, "options", team.data?.company_id],
    queryFn: () => allActiveSites(team.data?.company_id),
    enabled: !!team.data,
  });
  const candidates = useQuery({
    queryKey: [...keys.employees, "search", search],
    queryFn: () => listEmployees({ page: 1, size: 20, q: search, active: true }),
    enabled: adding,
  });

  const refresh = () => {
    void qc.invalidateQueries({ queryKey: keys.team(id) });
    void qc.invalidateQueries({ queryKey: keys.members(id) });
    void qc.invalidateQueries({ queryKey: keys.teams, exact: true });
  };
  const save = useMutation({
    mutationFn: () => updateTeam(id, { name: form.name, site_id: form.site_id || null }),
    onSuccess: () => {
      setEditing(false);
      notify(t("common.saved"));
      refresh();
    },
  });
  const add = useMutation({
    mutationFn: () => addMember(id, { employee_id: employee?.id ?? 0, valid_from: from }),
    onSuccess: () => {
      setAdding(false);
      notify(t("common.saved"));
      refresh();
    },
  });
  const end = useMutation({
    mutationFn: () => endMember(id, (ending as Member).id, endDate),
    onSuccess: () => {
      setEnding(null);
      notify(t("common.saved"));
      refresh();
    },
  });

  if (team.isPending) return <CircularProgress />;
  if (team.error) return <Alert severity="error">{errorMessage(team.error, t)}</Alert>;
  const siteName = sites.data?.find((s) => s.id === team.data.site_id)?.name;

  return (
    <>
      <Button component={RouterLink} to="/teams" startIcon={<ArrowBackIcon />} sx={{ mb: 1 }}>
        {t("team.back")}
      </Button>
      <Stack direction="row" alignItems="center" gap={2} flexWrap="wrap" sx={{ mb: 2 }}>
        <Typography variant="h5" component="h1">
          {team.data.name}
        </Typography>
        <ActiveChip active={team.data.active} />
        {siteName ? <Typography color="text.secondary">{siteName}</Typography> : null}
        {canWrite ? (
          <Box sx={{ ml: "auto" }}>
            <Button
              onClick={() => {
                save.reset();
                setForm({ name: team.data.name, site_id: team.data.site_id ?? "" });
                setEditing(true);
              }}
            >
              {t("common.edit")}
            </Button>
            <ActiveToggle
              name={team.data.name}
              active={team.data.active}
              onToggle={(a) => setTeamActive(id, a)}
              onDone={refresh}
            />
          </Box>
        ) : null}
      </Stack>

      <Paper variant="outlined" sx={{ p: 2 }}>
        <Stack direction="row" justifyContent="space-between" alignItems="center" sx={{ mb: 1 }}>
          <Typography variant="h6">{t("team.members")}</Typography>
          {canWrite ? (
            <Button
              variant="outlined"
              startIcon={<AddIcon />}
              onClick={() => {
                add.reset();
                setEmployee(null);
                setFrom(todayIso());
                setAdding(true);
              }}
            >
              {t("team.addMember")}
            </Button>
          ) : null}
        </Stack>
        <Box sx={{ overflowX: "auto" }}>
          <Table size="small">
            <TableHead>
              <TableRow>
                <TableCell>{t("employee.matricule")}</TableCell>
                <TableCell>{t("team.employee")}</TableCell>
                <TableCell>{t("assignment.from")}</TableCell>
                <TableCell>{t("assignment.to")}</TableCell>
                <TableCell />
              </TableRow>
            </TableHead>
            <TableBody>
              {(members.data ?? []).map((m) => (
                <TableRow key={m.id}>
                  <TableCell>{m.matricule}</TableCell>
                  <TableCell>{m.employee_name}</TableCell>
                  <TableCell>{m.valid_from}</TableCell>
                  <TableCell>{m.valid_to ?? t("assignment.openEnded")}</TableCell>
                  <TableCell align="right">
                    {canWrite && !m.valid_to ? (
                      <Button
                        size="small"
                        onClick={() => {
                          end.reset();
                          setEndDate(todayIso());
                          setEnding(m);
                        }}
                      >
                        {t("assignment.end")}
                      </Button>
                    ) : null}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </Box>
      </Paper>

      <FormDialog
        open={editing}
        title={t("common.edit")}
        onClose={() => setEditing(false)}
        onSubmit={() => save.mutate()}
        busy={save.isPending}
        error={save.error}
      >
        <TextField
          required
          label={t("team.name")}
          value={form.name}
          onChange={(e) => setForm({ ...form, name: e.target.value })}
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

      <FormDialog
        open={adding}
        title={t("team.addMember")}
        onClose={() => setAdding(false)}
        onSubmit={() => add.mutate()}
        busy={add.isPending}
        error={add.error}
        submitLabel={t("common.create")}
      >
        <Autocomplete
          options={candidates.data?.items ?? []}
          loading={candidates.isFetching}
          value={employee}
          onChange={(_e, v) => setEmployee(v)}
          onInputChange={(_e, v) => setSearch(v)}
          filterOptions={(x) => x}
          getOptionLabel={(e) => `${e.matricule} — ${e.last_name} ${e.first_name}`}
          isOptionEqualToValue={(a, b) => a.id === b.id}
          renderInput={(params) => <TextField {...params} required label={t("team.employee")} />}
        />
        <TextField
          required
          type="date"
          label={t("assignment.from")}
          value={from}
          slotProps={{ inputLabel: { shrink: true } }}
          onChange={(e) => setFrom(e.target.value)}
        />
      </FormDialog>

      <FormDialog
        open={!!ending}
        title={t("assignment.end")}
        maxWidth="xs"
        onClose={() => setEnding(null)}
        onSubmit={() => end.mutate()}
        busy={end.isPending}
        error={end.error}
      >
        <Typography>{ending?.employee_name}</Typography>
        <TextField
          required
          type="date"
          label={t("assignment.to")}
          value={endDate}
          slotProps={{ inputLabel: { shrink: true } }}
          onChange={(e) => setEndDate(e.target.value)}
        />
      </FormDialog>
    </>
  );
}
