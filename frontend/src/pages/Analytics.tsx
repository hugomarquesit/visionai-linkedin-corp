import { Alert, Box, Card, CardContent, CircularProgress, Typography } from '@mui/material';
import InsightsOutlinedIcon from '@mui/icons-material/InsightsOutlined';
import { useApi } from '@/hooks/useApi';
import LineChart from '@/components/LineChart';
import LiteMarkdown from '@/components/LiteMarkdown';
import EmptyState from '@/components/EmptyState';
import type { AnalyticsData } from '@/types';
import { formatDate } from '@/utils/format';

export default function Analytics() {
  const { data, loading, error } = useApi<AnalyticsData>('/api/analytics');

  const elements = data?.raw?.elements ?? [];
  const labels = elements.map((element) => formatDate(element.timeRange?.start));
  const impressions = elements.map((element) => element.totalShareStatistics?.impressionCount ?? 0);
  const engagements = elements.map((element) => Math.round((element.totalShareStatistics?.engagement ?? 0) * 10000) / 100);

  const hasData = impressions.some((value) => value > 0) || engagements.some((value) => value > 0);

  return (
    <Box>
      <Box sx={{ mb: 3.5 }}>
        <Typography variant="h5" component="h1">
          Analytics da Página
        </Typography>
        <Typography variant="body2" color="text.secondary" sx={{ mt: 0.5 }}>
          Impressões e engajamento da página corporativa (últimos 12 meses).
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
          {data.ai_insights && (
            <Card sx={{ mb: 3 }}>
              <CardContent>
                <Typography variant="h6" component="h2" sx={{ mb: 1 }}>
                  ✦ Insights da IA
                </Typography>
                <LiteMarkdown text={data.ai_insights} />
              </CardContent>
            </Card>
          )}

          {!hasData ? (
            <Card>
              <EmptyState
                icon={<InsightsOutlinedIcon sx={{ fontSize: 48 }} />}
                title="Sem dados de analytics"
                description="Quando a página corporativa retornar estatísticas de impressões e engajamento, os gráficos aparecem aqui."
              />
            </Card>
          ) : (
            <Card sx={{ mb: 3 }}>
              <CardContent>
                <Typography variant="h6" component="h2" sx={{ mb: 1 }}>
                  Impressões por Mês
                </Typography>
                <LineChart
                  labels={labels}
                  series={[{ name: 'Impressões', color: '#9EFF00', values: impressions }]}
                />
              </CardContent>
            </Card>
          )}

          {hasData && (
            <Card>
              <CardContent>
                <Typography variant="h6" component="h2" sx={{ mb: 1 }}>
                  Engajamento por Mês (%)
                </Typography>
                <LineChart
                  labels={labels}
                  series={[{ name: 'Engajamento %', color: '#38bdf8', values: engagements }]}
                />
              </CardContent>
            </Card>
          )}
        </>
      )}
    </Box>
  );
}
