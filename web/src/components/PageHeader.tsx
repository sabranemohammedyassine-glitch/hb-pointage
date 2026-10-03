import { Stack, Typography } from "@mui/material";

interface Props {
  title: string;
  actions?: React.ReactNode;
  children?: React.ReactNode;
}

/** Page title with actions on the right and an optional filter row underneath. */
export function PageHeader({ title, actions, children }: Props) {
  return (
    <Stack spacing={2} sx={{ mb: 2 }}>
      <Stack
        direction="row"
        alignItems="center"
        justifyContent="space-between"
        gap={2}
        flexWrap="wrap"
      >
        <Typography variant="h5" component="h1">
          {title}
        </Typography>
        <Stack direction="row" gap={1}>
          {actions}
        </Stack>
      </Stack>
      {children ? (
        <Stack direction={{ xs: "column", sm: "row" }} gap={2} alignItems={{ sm: "center" }}>
          {children}
        </Stack>
      ) : null}
    </Stack>
  );
}
