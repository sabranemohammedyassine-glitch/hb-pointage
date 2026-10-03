import { Alert, Paper } from "@mui/material";
import { DataGrid, type GridColDef, type GridPaginationModel } from "@mui/x-data-grid";
import { useTranslation } from "react-i18next";

import { errorMessage } from "./errors";

interface Props<T extends { id: number }> {
  rows: T[];
  total: number;
  loading: boolean;
  error?: unknown;
  columns: GridColDef<T>[];
  pagination: GridPaginationModel;
  onPaginationChange: (model: GridPaginationModel) => void;
  onRowClick?: (row: T) => void;
}

/** Server-paginated list (API `?page=&size=` is 1-based, the grid is 0-based). */
export function ResourceTable<T extends { id: number }>({
  rows,
  total,
  loading,
  error,
  columns,
  pagination,
  onPaginationChange,
  onRowClick,
}: Props<T>) {
  const { t } = useTranslation();
  if (error) return <Alert severity="error">{errorMessage(error, t)}</Alert>;
  return (
    <Paper variant="outlined">
      <DataGrid
        autoHeight
        rows={rows}
        columns={columns}
        rowCount={total}
        loading={loading}
        paginationMode="server"
        paginationModel={pagination}
        onPaginationModelChange={onPaginationChange}
        pageSizeOptions={[25, 50, 100]}
        disableRowSelectionOnClick
        disableColumnMenu
        onRowClick={onRowClick ? (p) => onRowClick(p.row) : undefined}
        sx={{ border: 0, "& .MuiDataGrid-row": { cursor: onRowClick ? "pointer" : "default" } }}
      />
    </Paper>
  );
}

export const DEFAULT_PAGINATION: GridPaginationModel = { page: 0, pageSize: 50 };

export function pageQuery(model: GridPaginationModel) {
  return { page: model.page + 1, size: model.pageSize };
}
