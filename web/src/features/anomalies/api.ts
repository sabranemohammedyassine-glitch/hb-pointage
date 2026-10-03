/** Anomaly queue (DE-API-07, FR-ANO-02). */
import { api, unwrap, type Schemas } from "../../api/client";
import type { ReportFilters } from "../../components/reportFilters";
import { clean, type PageQuery } from "../org/api";

export type QueueRow = Schemas["AnomalyQueueRow"];
export type AnomalyStatus = "OPEN" | "RESOLVED" | "DISMISSED" | "AUTO_CLEARED";

export const ANOMALY_CODES = [
  "MISSING_IN",
  "MISSING_OUT",
  "UNCLOSED",
  "OUT_OF_ZONE",
  "GPS_UNAVAILABLE",
  "GPS_INACCURATE",
  "MOCK_LOCATION",
  "INCOHERENT_SEQUENCE",
  "AUTO_EXIT_UNCERTAIN",
  "NO_SCHEDULE",
  "CLOCK_DRIFT",
  "OFFLINE_LATE_SYNC",
  "ABSENT",
  "WORKED_WHILE_ABSENT",
];

export const keys = { queue: ["anomalies"] as const };

export const listAnomalyDays = (
  q: PageQuery &
    ReportFilters & {
      code?: string;
      severity?: "BLOCKING" | "WARNING";
      status?: AnomalyStatus;
    },
) => unwrap(api.GET("/api/v1/anomalies", { params: { query: clean(q) } }));
