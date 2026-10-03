import { Stack, TextField } from "@mui/material";
import { useTranslation } from "react-i18next";

export interface EmployeeFieldsState {
  matricule: string;
  last_name: string;
  first_name: string;
  job_title: string;
  department: string;
  hire_date: string;
  email: string;
  phone: string;
  mobile_login: string;
}

export const EMPTY_EMPLOYEE: EmployeeFieldsState = {
  matricule: "",
  last_name: "",
  first_name: "",
  job_title: "",
  department: "",
  hire_date: "",
  email: "",
  phone: "",
  mobile_login: "",
};

/** Empty strings become null so optional fields are cleared rather than sent as "". */
export function employeeBody(f: EmployeeFieldsState) {
  const opt = (v: string) => (v.trim() === "" ? null : v.trim());
  return {
    matricule: f.matricule,
    last_name: f.last_name,
    first_name: f.first_name,
    job_title: opt(f.job_title),
    department: opt(f.department),
    hire_date: opt(f.hire_date),
    email: opt(f.email),
    phone: opt(f.phone),
    mobile_login: opt(f.mobile_login),
  };
}

interface Props {
  value: EmployeeFieldsState;
  onChange: (next: EmployeeFieldsState) => void;
  errors: Record<string, string>;
  disabled?: boolean;
}

/** FR-ORG-03 identity and HR fields. */
export function EmployeeFields({ value: f, onChange, errors, disabled }: Props) {
  const { t } = useTranslation();
  const field = (key: keyof EmployeeFieldsState, label: string, extra: object = {}) => (
    <TextField
      fullWidth
      label={label}
      value={f[key]}
      disabled={disabled}
      onChange={(e) => onChange({ ...f, [key]: e.target.value })}
      error={!!errors[key]}
      helperText={errors[key]}
      {...extra}
    />
  );
  return (
    <>
      <Stack direction={{ xs: "column", sm: "row" }} gap={2}>
        {field("matricule", t("employee.matricule"), { required: true })}
        {field("mobile_login", t("employee.mobileLogin"))}
      </Stack>
      <Stack direction={{ xs: "column", sm: "row" }} gap={2}>
        {field("last_name", t("employee.lastName"), { required: true })}
        {field("first_name", t("employee.firstName"), { required: true })}
      </Stack>
      <Stack direction={{ xs: "column", sm: "row" }} gap={2}>
        {field("job_title", t("employee.jobTitle"))}
        {field("department", t("employee.department"))}
      </Stack>
      <Stack direction={{ xs: "column", sm: "row" }} gap={2}>
        {field("hire_date", t("employee.hireDate"), {
          type: "date",
          slotProps: { inputLabel: { shrink: true } },
        })}
        {field("email", t("employee.email"), { type: "email" })}
        {field("phone", t("employee.phone"))}
      </Stack>
    </>
  );
}
