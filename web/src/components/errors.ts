import type { TFunction } from "i18next";

import { ApiError } from "../api/client";

/** Human message for an error, using the API error code when it is translated. */
export function errorMessage(error: unknown, t: TFunction): string {
  if (error instanceof ApiError) {
    const key = `errors.codes.${error.code}`;
    const translated = t(key);
    return translated === key ? error.problem.title : translated;
  }
  return t("errors.generic");
}

/** Field name → message, from a 422 VALIDATION_ERROR (loc = ["body", field, ...]). */
export function fieldErrors(error: unknown): Record<string, string> {
  if (!(error instanceof ApiError) || !error.problem.errors) return {};
  const out: Record<string, string> = {};
  for (const e of error.problem.errors) {
    const field = e.loc[0] === "body" ? e.loc[1] : undefined;
    if (typeof field === "string" && !out[field]) out[field] = e.msg;
  }
  return out;
}
