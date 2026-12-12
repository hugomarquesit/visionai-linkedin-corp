import { Alert, Box, Card, CardContent, CircularProgress, Stack, Typography } from '@mui/material';
import GroupsIcon from '@mui/icons-material/Groups';
import PeopleOutlineIcon from '@mui/icons-material/PeopleOutline';
import { useApi } from '@/hooks/useApi';
import EmptyState from '@/components/EmptyState';
import LiteMarkdown from '@/components/LiteMarkdown';
import StatCard from '@/components/StatCard';
import type { FollowerCountItem, FollowersResponse } from '@/types';
import { formatNumber } from '@/utils/format';

const GROUPS: Array<{ key: 'followerCountsByIndustry' | 'followerCountsBySeniority' | 'followerCountsByFunction' | 'followerCountsByStaffCountRange'; label: string; nameKey: 'industry' | 'seniority' | 'function' | 'staffCountRange' }> = [
  { key: 'followerCountsByIndustry', label: 'Por Indústria', nameKey: 'industry' },
  { key: 'followerCountsBySeniority', label: 'Por Seniority', nameKey: 'seniority' },
  { key: 'followerCountsByFunction', label: 'Por Função', nameKey: 'function' },
  { key: 'followerCountsByStaffCountRange', label: 'Por Tamanho de Empresa', nameKey: 'staffCountRange' },
];

function cleanName(name: string | undefined): string {
  if (!name) return '—';
  return name.replace('urn:li:', '').replace(/:/g, ' ').slice(0, 24);
}

function FollowerGroupCard({ label, items, nameKey }: { label: string; items: FollowerCountItem[]; nameKey: 'industry' | 'seniority' | 'function' | 'staffCountRange' }) {
  const maxCount = Math.max(1, ...items.map((item) => item.followerCounts?.organicFollowerCount ?? 0));
  return (
    <Card>
      <CardContent>
        <Typography variant="h6" component="h2" sx={{ mb: 1.5 }}>
          {label}
        </Typography>
        <Stack spacing={1}>
          {items.map((item, index) => {
            const count = item.followerCounts?.organicFollowerCount ?? 0;
            return (
              <Box key={index}>
                <Box sx={{ display: 'flex', justifyContent: 'space-between', mb: 0.25 }}>
                  <Typography variant="body2" color="text.secondary">
                    {cleanName(item[nameKey])}
                  </Typography>
                  <Typography variant="body2" color="text.primary">
                    {formatNumber(count)}
                  </Typography>
                </Box>
                <Box sx={{ height: 6, borderRadius: 1, bgcolor: 'background.default', overflow: 'hidden' }}>
                  <Box sx={{ width: `${(count / maxCount) * 100}%`, height: '100%', bgcolor: 'primary.main' }} />
                </Box>
              </Box>
            );
          })}
        </Stack>
      </CardContent>
    </Card>
  );
}

export default function Followers() {
  const { data, loading, error } = useApi<FollowersResponse>('/api/followers');

  return (
    <Box>
      <Box sx={{ mb: 3.5 }}>
        <Typography variant="h5" component="h1">
          Seguidores
        </Typography>
        <Typography variant="body2" color="text.secondary" sx={{ mt: 0.5 }}>
          Contagem e análise demográfica dos seguidores da página VisionAI.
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
          {data.count > 0 ? (
            <Box sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr', sm: '2fr' }, gap: 2.5, mb: 2.5 }}>
              <StatCard
                label="Total de Seguidores"
                value={formatNumber(data.count)}
                icon={<GroupsIcon />}
              />
              {data.ai_analysis && (
                <Card>
                  <CardContent>
                    <Typography variant="h6" component="h2" sx={{ mb: 1 }}>
                      ✦ Análise da IA
                    </Typography>
                    <LiteMarkdown text={data.ai_analysis} />
                  </CardContent>
                </Card>
              )}
            </Box>
          ) : (
            <Card sx={{ mb: 2.5 }}>
              <EmptyState
                icon={<PeopleOutlineIcon sx={{ fontSize: 48 }} />}
                title="Nenhum seguidor encontrado"
                description="Quando a página corporativa retornar seguidores, o total e a análise demográfica aparecem aqui."
              />
            </Card>
          )}

          {data.count > 0 && data.statistics?.elements?.[0] && (
            <Box sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr', md: '2fr' }, gap: 2.5 }}>
              {GROUPS.map((group) => {
                const items = data.statistics?.elements?.[0]?.[group.key] ?? [];
                if (!items.length) return null;
                return <FollowerGroupCard key={group.key} label={group.label} items={items} nameKey={group.nameKey} />;
              })}
            </Box>
          )}
        </>
      )}
    </Box>
  );
}
