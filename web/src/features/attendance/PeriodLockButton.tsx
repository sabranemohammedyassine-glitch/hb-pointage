import LockIcon from "@mui/icons-material/Lock";
import LockOpenIcon from "@mui/icons-material/LockOpen";
import { Button, Checkbox, FormControlLabel, Tooltip } from "@mui/material";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { ApiError } from "../../api/client";
import { useNotify } from "../../components/Notifier";
import { ReasonDialog } from "../../components/ReasonDialog";
import { keys, listPeriods, lockPeriod, unlockPeriod } from "./api";
import { frDate } from "./time";

interface Props {
  /** Month as YYYY-MM. */
  month: string;
  companyId?: number;
}

/** Locks or reopens a payroll month (FR-CAL-11); both need a reason and are audited. */
export function PeriodLockButton({ month, companyId }: Props) {
  const { t } = useTranslation();
  const qc = useQueryClient();
  const notify = useNotify();
  const [open, setOpen] = useState(false);
  const [force, setForce] = useState(false);
  const periods = useQuery({
    queryKey: [...keys.periods, companyId],
    queryFn: () => listPeriods(companyId),
  });
  const lock = (periods.data ?? []).find((p) => p.month.slice(0, 7) === month);
  const done = () => {
    setOpen(false);
    setForce(false);
    void qc.invalidateQueries({ queryKey: keys.periods });
    void qc.invalidateQueries({ queryKey: keys.days });
  };
  const mutation = useMutation({
    mutationFn: async (reason: string): Promise<number | null> => {
      if (lock) return (await unlockPeriod(month, { reason, company_id: companyId })).queued;
      await lockPeriod(month, { reason, force, company_id: companyId });
      return null;
    },
    onSuccess: (queued) => {
      notify(
        queued === null
          ? t("attendance.lockedDone")
          : t("attendance.unlockedDone", { count: queued }),
      );
      done();
    },
  });
  const notReady = mutation.error instanceof ApiError && mutation.error.code === "PERIOD_NOT_READY";
  const label = frDate(`${month}-01`).slice(3);

  return (
    <>
      <Tooltip
        title={
          lock
            ? t("attendance.lockedBy", {
                name: lock.locked_by_name ?? "",
                date: frDate(lock.locked_at.slice(0, 10)),
              })
            : t("attendance.lockHelp")
        }
      >
        <Button
          startIcon={lock ? <LockOpenIcon /> : <LockIcon />}
          onClick={() => {
            mutation.reset();
            setOpen(true);
          }}
        >
          {lock ? t("attendance.unlock") : t("attendance.lock")} ({label})
        </Button>
      </Tooltip>
      <ReasonDialog
        open={open}
        title={t(lock ? "attendance.unlockTitle" : "attendance.lockTitle", { month: label })}
        help={t(lock ? "attendance.unlockHelp" : "attendance.lockHelp")}
        busy={mutation.isPending}
        error={mutation.error}
        onClose={() => setOpen(false)}
        onSubmit={(reason) => mutation.mutate(reason)}
      >
        {!lock && notReady ? (
          <FormControlLabel
            control={<Checkbox checked={force} onChange={(e) => setForce(e.target.checked)} />}
            label={t("attendance.force")}
          />
        ) : null}
      </ReasonDialog>
    </>
  );
}
