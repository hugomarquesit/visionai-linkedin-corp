import { Box, CircularProgress, Typography } from '@mui/material';
import { Navigate, Route, Routes } from 'react-router-dom';
import Layout from '@/components/Layout';
import { useAuth } from '@/contexts/AuthContext';
import Analytics from '@/pages/Analytics';
import Calendar from '@/pages/Calendar';
import Dashboard from '@/pages/Dashboard';
import Followers from '@/pages/Followers';
import Login from '@/pages/Login';
import NotFound from '@/pages/NotFound';
import Org from '@/pages/Org';
import Profile from '@/pages/Profile';
import Posts from '@/pages/Posts';
import Studio from '@/pages/Studio';
import AiSettings from '@/pages/AiSettings';

function ProtectedLayout() {
  const { isAuthenticated, isLoading } = useAuth();

  if (isLoading) {
    return (
      <Box
        sx={{
          minHeight: '100dvh',
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          justifyContent: 'center',
          gap: 2,
        }}
      >
        <CircularProgress />
        <Typography variant="body2" color="text.secondary">
          Carregando…
        </Typography>
      </Box>
    );
  }

  if (!isAuthenticated) return <Navigate to="/login" replace />;

  return <Layout />;
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route element={<ProtectedLayout />}>
        <Route path="/" element={<Dashboard />} />
        <Route path="/dashboard" element={<Dashboard />} />
        <Route path="/studio" element={<Studio />} />
        <Route path="/posts" element={<Posts />} />
        <Route path="/calendar" element={<Calendar />} />
        <Route path="/analytics" element={<Analytics />} />
        <Route path="/followers" element={<Followers />} />
        <Route path="/org" element={<Org />} />
        <Route path="/profile" element={<Profile />} />
        <Route path="/ai-settings" element={<AiSettings />} />
      </Route>
      <Route path="*" element={<NotFound />} />
    </Routes>
  );
}
