import { Alert, Box, Card, CardContent, CircularProgress, Typography } from '@mui/material';
import PersonOutlineIcon from '@mui/icons-material/PersonOutline';
import { useApi } from '@/hooks/useApi';
import EmptyState from '@/components/EmptyState';
import StatCard from '@/components/StatCard';
import type { ProfileAnalytics } from '@/types';
import { formatNumber } from '@/utils/format';

function formatDay(element: { dateRange?: { start?: { day?: number; month?: number; year?: number } } }): string {
  const start = element.dateRange?.start;
  if (!start || start.day === undefined || start.month === undefined || start.year === undefined) return '—';
  const day = String(start.day).padStart(2, '0');
  const month = String(start.month).padStart(2, '0');
  return `${day}/${month}/${start.year}`;
}

export default function Profile() {
  const { data, loading, error } = useApi<ProfileAnalytics>('/api/analytics/profile');

  const totals = data?.post_totals ?? data?.post_analytics?.totals ?? {};
  const daily = data?.profile_views?.elements ?? [];
  const recent = [...daily].slice(-7).reverse();

  return (
    <Box>
      <Box sx={{ mb: 3.5 }}>
        <Typography variant="h5" component="h1">
          Perfil Pessoal
        </Typography>
        <Typography variant="body2" color="text.secondary" sx={{ mt: 0.5 }}>
          Analytics do perfil pessoal de Hugo Marques (últimos 30 dias).
        </Typography>
      </Box>

      {error && (
        <Alert severity="error" sx={{ mb: 3 }}>
          {error}
        </Alert>
      )}

      {loading && (
        <Box sx={{ display: 'flex', justifyContent: 'center', py: 6 }}>
          <CircularProgress />
        </Box>
      )}

      {!loading && !error && data && (
        <>
          <Box
            sx={{
              display: 'grid',
              gridTemplateColumns: { xs: '1fr', sm: '2fr 1fr' },
              gap: 2.5,
              mb: 2.5,
            }}
          >
            <StatCard label="Tamanho da Rede" value={formatNumber(data.network_size)} icon={<PersonOutlineIcon />} />
            <StatCard label="Seguidores Pessoais" value={formatNumber(data.followers_count ?? data.profile_views?.followers_count ?? 0)} />
            <StatCard label="Impressões (30d)" value={formatNumber(totals.impressions ?? 0)} />
            <StatCard label="Alcance Único (30d)" value={formatNumber(totals.members_reached ?? 0)} />
            <StatCard label="Reações (30d)" value={formatNumber(totals.reactions ?? 0)} />
            <StatCard label="Comentários (30d)" value={formatNumber(totals.comments ?? 0)} />
            <StatCard label="Reposts (30d)" value={formatNumber(totals.reshares ?? 0)} />
          </Box>

          {recent.length > 0 && (
            <Card>
              <CardContent>
                <Typography variant="h6" component="h2" sx={{ mb: 1 }}>
                  Novos Seguidores por Dia (Recente)
                </Typography>
                {recent.map((element, index) => (
                  <Box
                    key={index}
                    sx={{
                      display: 'flex',
                      justifyContent: 'space-between',
                      py: 0.75,
                      borderBottom: index === recent.length - 1 ? 0 : 1,
                      borderColor: 'divider',
                    }}
                  >
                    <Typography variant="body2" color="text.secondary">
                      {formatDay(element)}
                    </Typography>
                    <Typography variant="body2" color="primary.main">
                      +{formatNumber(element.memberFollowersCount ?? 0)} seguidores
                    </Typography>
                  </Box>
                ))}
              </CardContent>
            </Card>
          )}

          {(!data.followers_count && !totals && recent.length === 0) && (
            <Card>
              <EmptyState
                icon={<PersonOutlineIcon sx={{ fontSize: 48 }} />}
                title="Sem dados de analytics pessoais"
                description="Quando o perfil pessoal retornar seguidores e métricas de posts, elas aparecem aqui."
              />
            </Card>
          )}
        </>
      )}
    </Box>
  );
}
