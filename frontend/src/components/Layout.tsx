import { useState } from 'react';
import {
  AppBar,
  Box,
  Button,
  Chip,
  Divider,
  Drawer,
  IconButton,
  List,
  ListItem,
  ListItemButton,
  ListItemIcon,
  ListItemText,
  Toolbar,
  Typography,
} from '@mui/material';
import ArticleOutlinedIcon from '@mui/icons-material/ArticleOutlined';
import AutoAwesomeOutlinedIcon from '@mui/icons-material/AutoAwesomeOutlined';
import BusinessOutlinedIcon from '@mui/icons-material/BusinessOutlined';
import CalendarMonthOutlinedIcon from '@mui/icons-material/CalendarMonthOutlined';
import DashboardOutlinedIcon from '@mui/icons-material/DashboardOutlined';
import InsightsOutlinedIcon from '@mui/icons-material/InsightsOutlined';
import LogoutIcon from '@mui/icons-material/Logout';
import MenuIcon from '@mui/icons-material/Menu';
import OpenInNewIcon from '@mui/icons-material/OpenInNew';
import PeopleOutlineIcon from '@mui/icons-material/PeopleOutline';
import PersonOutlineIcon from '@mui/icons-material/PersonOutline';
import SettingsOutlinedIcon from '@mui/icons-material/SettingsOutlined';
import { Link as RouterLink, Outlet, useLocation, useNavigate } from 'react-router-dom';
import type { ReactNode } from 'react';
import { BrandLockup } from '@/components/Brand';
import { useAuth } from '@/contexts/AuthContext';

const drawerWidth = 272;

interface AppRoute {
  path: string;
  label: string;
  icon: ReactNode;
}

/** Ecrãs já migrados para a interface MUI. */
const APP_ROUTES: AppRoute[] = [
  { path: '/dashboard', label: 'Dashboard', icon: <DashboardOutlinedIcon /> },
  { path: '/studio', label: 'Estúdio IA', icon: <AutoAwesomeOutlinedIcon /> },
  { path: '/posts', label: 'Posts', icon: <ArticleOutlinedIcon /> },
];

/** Ecrãs ainda na versão atual do app; abrem com navegação completa. */
const LEGACY_ROUTES: Array<{ href: string; label: string; icon: ReactNode }> = [
  { href: '/calendar', label: 'Calendário', icon: <CalendarMonthOutlinedIcon /> },
  { href: '/analytics', label: 'Analytics', icon: <InsightsOutlinedIcon /> },
  { href: '/followers', label: 'Seguidores', icon: <PeopleOutlineIcon /> },
  { href: '/org', label: 'Organização', icon: <BusinessOutlinedIcon /> },
  { href: '/profile', label: 'Perfil pessoal', icon: <PersonOutlineIcon /> },
  { href: '/ai-settings', label: 'Config IA & APIs', icon: <SettingsOutlinedIcon /> },
];

function SidebarContent({ onNavigate }: { onNavigate?: () => void }) {
  const { role, logout } = useAuth();
  const navigate = useNavigate();
  const { pathname } = useLocation();
  const isReviewer = role === 'reviewer';

  const handleLogout = async () => {
    await logout();
    navigate('/login', { replace: true });
  };

  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', height: '100%' }}>
      <Box sx={{ px: 3, py: 2.5 }}>
        <BrandLockup />
      </Box>

      <Box
        component="nav"
        aria-label="Navegação principal"
        sx={{ px: 2, flex: '1 1 auto', minHeight: 0, overflowY: 'auto' }}
      >
        <Typography variant="overline" component="div" sx={{ px: 2, color: 'text.disabled' }}>
          Nova interface
        </Typography>
        <List disablePadding>
          {APP_ROUTES.map((item) => {
            const active = pathname === item.path;
            return (
              <ListItem key={item.path} disablePadding>
                <ListItemButton
                  component={RouterLink}
                  to={item.path}
                  onClick={onNavigate}
                  selected={active}
                  sx={{
                    borderRadius: 1.5,
                    py: 1,
                    mb: 0.25,
                    '&.Mui-selected': { color: 'primary.main' },
                    '&.Mui-selected .MuiListItemIcon-root': { color: 'primary.main' },
                  }}
                >
                  <ListItemIcon sx={{ minWidth: 36, color: active ? 'primary.main' : 'text.secondary' }}>
                    {item.icon}
                  </ListItemIcon>
                  <ListItemText
                    primary={item.label}
                    primaryTypographyProps={{ fontWeight: active ? 600 : 500 }}
                  />
                </ListItemButton>
              </ListItem>
            );
          })}
        </List>

        <Divider sx={{ my: 2 }} />

        <Typography variant="overline" component="div" sx={{ px: 2, color: 'text.disabled' }}>
          Versão atual do app
        </Typography>
        <List disablePadding>
          {LEGACY_ROUTES.map((item) => (
            <ListItem key={item.href} disablePadding>
              <ListItemButton
                component="a"
                href={item.href}
                onClick={onNavigate}
                sx={{ borderRadius: 1.5, py: 1, mb: 0.25 }}
              >
                <ListItemIcon sx={{ minWidth: 36, color: 'text.secondary' }}>{item.icon}</ListItemIcon>
                <ListItemText primary={item.label} primaryTypographyProps={{ fontSize: '0.9rem' }} />
                <OpenInNewIcon sx={{ fontSize: 14, color: 'text.disabled' }} />
              </ListItemButton>
            </ListItem>
          ))}
        </List>
      </Box>

      <Box sx={{ px: 2.5, pb: 2.5, pt: 1, display: 'flex', flexDirection: 'column', gap: 1.5 }}>
        {isReviewer && <Chip color="info" size="small" label="Modo Revisão (somente leitura)" />}
        <Button fullWidth variant="outlined" startIcon={<LogoutIcon />} onClick={handleLogout}>
          Sair
        </Button>
      </Box>
    </Box>
  );
}

export default function Layout() {
  const [mobileOpen, setMobileOpen] = useState(false);
  const { role } = useAuth();

  return (
    <Box sx={{ display: 'flex', minHeight: '100dvh' }}>
      <AppBar
        position="fixed"
        color="default"
        elevation={0}
        sx={{
          zIndex: (theme) => theme.zIndex.drawer + 1,
          bgcolor: 'background.default',
          ml: { md: `${drawerWidth}px` },
          width: { md: `calc(100% - ${drawerWidth}px)` },
        }}
      >
        <Toolbar sx={{ gap: 1.5 }}>
          <IconButton
            color="inherit"
            edge="start"
            onClick={() => setMobileOpen(true)}
            sx={{ display: { md: 'none' } }}
            aria-label="Abrir menu"
          >
            <MenuIcon />
          </IconButton>
          <Box sx={{ display: { md: 'none' } }}>
            <BrandLockup size={28} />
          </Box>
          <Typography variant="body2" color="text.secondary" sx={{ display: { xs: 'none', md: 'block' } }}>
            Gerenciador LinkedIn Corporativo
          </Typography>
          <Box sx={{ flexGrow: 1 }} />
          <Chip
            size="small"
            color="primary"
            label="Beta"
            sx={{ display: { xs: 'none', sm: 'inline-flex' } }}
          />
          {role === 'reviewer' && (
            <Chip
              size="small"
              color="info"
              label="Modo Revisão"
              sx={{ display: { md: 'none' } }}
            />
          )}
        </Toolbar>
      </AppBar>

      <Box component="nav" sx={{ width: { md: drawerWidth }, flexShrink: { md: 0 } }}>
        <Drawer
          variant="temporary"
          open={mobileOpen}
          onClose={() => setMobileOpen(false)}
          sx={{
            display: { xs: 'block', md: 'none' },
            '& .MuiDrawer-paper': { boxSizing: 'border-box', width: drawerWidth },
          }}
        >
          <SidebarContent onNavigate={() => setMobileOpen(false)} />
        </Drawer>
        <Drawer
          variant="permanent"
          open
          sx={{
            display: { xs: 'none', md: 'block' },
            '& .MuiDrawer-paper': { boxSizing: 'border-box', width: drawerWidth },
          }}
        >
          <SidebarContent />
        </Drawer>
      </Box>

      <Box
        component="main"
        sx={{ flexGrow: 1, minWidth: 0, width: { md: `calc(100% - ${drawerWidth}px)` } }}
      >
        <Box
          sx={{
            maxWidth: 1320,
            mx: 'auto',
            px: { xs: 2, sm: 3, md: 4 },
            pt: { xs: 7, sm: 8 },
            pb: 6,
          }}
        >
          <Outlet />
        </Box>
      </Box>
    </Box>
  );
}
