import AccountCircle from "@mui/icons-material/AccountCircle";
import ApartmentIcon from "@mui/icons-material/Apartment";
import BadgeIcon from "@mui/icons-material/Badge";
import CalendarMonthIcon from "@mui/icons-material/CalendarMonth";
import EventBusyIcon from "@mui/icons-material/EventBusy";
import EventIcon from "@mui/icons-material/Event";
import GroupsIcon from "@mui/icons-material/Groups";
import DashboardIcon from "@mui/icons-material/Dashboard";
import FileDownloadIcon from "@mui/icons-material/FileDownload";
import FingerprintIcon from "@mui/icons-material/Fingerprint";
import TaskAltIcon from "@mui/icons-material/TaskAlt";
import WarningAmberIcon from "@mui/icons-material/WarningAmber";
import MenuIcon from "@mui/icons-material/Menu";
import PlaceIcon from "@mui/icons-material/Place";
import ManageAccountsIcon from "@mui/icons-material/ManageAccounts";
import RuleIcon from "@mui/icons-material/Rule";
import TimerIcon from "@mui/icons-material/Timer";
import {
  AppBar,
  Box,
  Divider,
  Drawer,
  IconButton,
  List,
  ListItemButton,
  ListItemIcon,
  ListItemText,
  Menu,
  MenuItem,
  Toolbar,
  Typography,
  useMediaQuery,
  useTheme,
} from "@mui/material";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { NavLink, Outlet, useLocation } from "react-router-dom";

import { ChangePasswordDialog } from "../auth/ChangePasswordDialog";
import { useAuth } from "../auth/useAuth";
import { NAV } from "./nav";

const DRAWER_WIDTH = 232;

const ICONS: Record<string, React.ReactNode> = {
  "/": <DashboardIcon />,
  "/anomalies": <WarningAmberIcon />,
  "/validation": <TaskAltIcon />,
  "/punches": <FingerprintIcon />,
  "/exports": <FileDownloadIcon />,
  "/companies": <ApartmentIcon />,
  "/sites": <PlaceIcon />,
  "/employees": <BadgeIcon />,
  "/teams": <GroupsIcon />,
  "/users": <ManageAccountsIcon />,
  "/schedules": <CalendarMonthIcon />,
  "/absences": <EventBusyIcon />,
  "/holidays": <EventIcon />,
  "/rules": <RuleIcon />,
  "/attendance": <TimerIcon />,
};

/** App shell: role-filtered navigation, permanent on desktop, a drawer on phones. */
export function Layout() {
  const { t } = useTranslation();
  const { me, hasRole, logout } = useAuth();
  const theme = useTheme();
  const desktop = useMediaQuery(theme.breakpoints.up("md"));
  const location = useLocation();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [menuAnchor, setMenuAnchor] = useState<HTMLElement | null>(null);
  const [changingPassword, setChangingPassword] = useState(false);

  const items = NAV.filter((n) => hasRole(...n.roles));
  const isActive = (path: string) =>
    path === "/" ? location.pathname === "/" : location.pathname.startsWith(path);

  const drawer = (
    <>
      <Toolbar />
      <List component="nav" aria-label="navigation">
        {items.map((n) => (
          <ListItemButton
            key={n.path}
            component={NavLink}
            to={n.path}
            selected={isActive(n.path)}
            onClick={() => setMobileOpen(false)}
          >
            <ListItemIcon>{ICONS[n.path]}</ListItemIcon>
            <ListItemText primary={t(n.labelKey)} />
          </ListItemButton>
        ))}
      </List>
    </>
  );

  return (
    <Box sx={{ display: "flex", minHeight: "100vh" }}>
      <AppBar position="fixed" sx={{ zIndex: (th) => th.zIndex.drawer + 1 }}>
        <Toolbar>
          {!desktop ? (
            <IconButton
              color="inherit"
              edge="start"
              aria-label="menu"
              sx={{ mr: 1 }}
              onClick={() => setMobileOpen(true)}
            >
              <MenuIcon />
            </IconButton>
          ) : null}
          <Typography variant="h6" noWrap sx={{ flexGrow: 1 }}>
            {t("app.title")}
          </Typography>
          <IconButton
            color="inherit"
            aria-label={me?.full_name}
            onClick={(e) => setMenuAnchor(e.currentTarget)}
          >
            <AccountCircle />
          </IconButton>
          <Menu anchorEl={menuAnchor} open={!!menuAnchor} onClose={() => setMenuAnchor(null)}>
            <MenuItem disabled>
              <Box>
                <Typography variant="body2">{me?.full_name}</Typography>
                <Typography variant="caption" color="text.secondary">
                  {me?.roles.map((r) => t(`roles.${r}`)).join(", ")}
                </Typography>
              </Box>
            </MenuItem>
            <Divider />
            <MenuItem
              onClick={() => {
                setMenuAnchor(null);
                setChangingPassword(true);
              }}
            >
              {t("auth.changePassword")}
            </MenuItem>
            <MenuItem
              onClick={() => {
                setMenuAnchor(null);
                void logout();
              }}
            >
              {t("auth.logout")}
            </MenuItem>
          </Menu>
        </Toolbar>
      </AppBar>

      <Box component="nav" sx={{ width: { md: DRAWER_WIDTH }, flexShrink: { md: 0 } }}>
        <Drawer
          variant={desktop ? "permanent" : "temporary"}
          open={desktop || mobileOpen}
          onClose={() => setMobileOpen(false)}
          ModalProps={{ keepMounted: true }}
          sx={{ "& .MuiDrawer-paper": { width: DRAWER_WIDTH, boxSizing: "border-box" } }}
        >
          {drawer}
        </Drawer>
      </Box>

      <Box component="main" sx={{ flexGrow: 1, minWidth: 0, p: { xs: 2, sm: 3 } }}>
        <Toolbar />
        <Outlet />
      </Box>

      <ChangePasswordDialog open={changingPassword} onClose={() => setChangingPassword(false)} />
    </Box>
  );
}
