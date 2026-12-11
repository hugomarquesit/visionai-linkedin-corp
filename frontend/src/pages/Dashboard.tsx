import {
  Alert,
  Box,
  Button,
  Card,
  CardContent,
  Skeleton,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  Typography,
} from '@mui/material';
import ArticleOutlinedIcon from '@mui/icons-material/ArticleOutlined';
import AutoAwesomeOutlinedIcon from '@mui/icons-material/AutoAwesomeOutlined';
import ChatBubbleOutlineIcon from '@mui/icons-material/ChatBubbleOutline';
import FavoriteBorderIcon from '@mui/icons-material/FavoriteBorder';
import GroupsIcon from '@mui/icons-material/Groups';
import InsightsOutlinedIcon from '@mui/icons-material/InsightsOutlined';
import PendingActionsOutlinedIcon from '@mui/icons-material/PendingActionsOutlined';
import QueryStatsOutlinedIcon from '@mui/icons-material/QueryStatsOutlined';
import RocketLaunchOutlinedIcon from '@mui/icons-material/RocketLaunchOutlined';
import ScheduleIcon from '@mui/icons-material/Schedule';
import VisibilityOutlinedIcon from '@mui/icons-material/VisibilityOutlined';
import { Link as RouterLink } from 'react-router-dom';
import type { ReactNode } from 'react';
import EmptyState from '@/components/EmptyState';
import LiteMarkdown from '@/components/LiteMarkdown';
import StatCard from '@/components/StatCard';
import { useApi } from '@/hooks/useApi';
import { useAuth } from '@/contexts/AuthContext';
import type { DashboardData } from '@/types';
import { formatMonth, formatNumber, formatPercent, humanizeErrorText } from '@/utils/format';

const KPI_COLUMNS = { xs: '1fr', sm: 'repeat(2, 1fr)', md: 'repeat(3, 1fr)' };

function PipelineTile({ label, value, icon }: { label: string; value?: number; icon: ReactNode }) {
  return (
    <Box
      sx={{
        display: 'flex',
        alignItems: 'center',
        gap: 2,
        p: 2,
        borderRadius: 2,
        bgcolor: 'background.default',
      }}
    >
      <Box sx={{ color: 'text.secondary', display: 'flex' }}>{icon}</Box>
      <Box>
        <Typography
          component="div"
          sx={{
            fontSize: '1.5rem',
            fontWeight: 700,
            lineHeight: 1.2,
            fontVariantNumeric: 'tabular-nums',
            color: 'text.primary',
          }}
        >
          {formatNumber(value)}
        </Typography>
        <Typography variant="body2" color="text.secondary">
          {label}
        </Typography>
      </Box>
    </Box>
  );
}

export default function Dashboard() {
  const { role } = useAuth();
  const isReviewer = role === 'reviewer';
  const { data, loading, error, reload } = useApi<DashboardData>('/api/dashboard');

  const kpis = data?.kpis ?? {};
  const pageStats = data?.page_stats ?? {};
  const pipeline = data?.pipeline ?? {};
  const monthly = data?.monthly_data ?? [];
  const hasLinkedInData = Boolean(
    kpis.followers ||
      kpis.total_impressions_12m ||
      kpis.total_likes_12m ||
      kpis.total_comments_12m ||
      pageStats.page_views ||
      pageStats.website_clicks
  );
  const statsFailure = data?.diagnostics?.share_stats_ok === false ? data.diagnostics : null;

  const statCards = [
    { label: 'Seguidores', value: formatNumber(kpis.followers), icon: <GroupsIcon /> },
    {
      label: 'Impressões · 12 meses',
      value: formatNumber(kpis.total_impressions_12m),
      icon: <VisibilityOutlinedIcon />,
    },
    {
      label: 'Curtidas · 12 meses',
      value: formatNumber(kpis.total_likes_12m),
      icon: <FavoriteBorderIcon />,
    },
    {
      label: 'Comentários · 12 meses',
      value: formatNumber(kpis.total_comments_12m),
      icon: <ChatBubbleOutlineIcon />,
    },
    {
      label: 'Engajamento médio',
      value: formatPercent(kpis.avg_engagement_pct),
      icon: <InsightsOutlinedIcon />,
    },
    {
      label: 'Visitas à página',
      value: formatNumber(pageStats.page_views),
      hint: pageStats.website_clicks
        ? `${formatNumber(pageStats.website_clicks)} cliques no site`
        : undefined,
      icon: <QueryStatsOutlinedIcon />,
    },
  ];

  return (
    <Box>
      <Box sx={{ display: 'flex', flexWrap: 'wrap', alignItems: 'flex-end', gap: 2, mb: 3.5 }}>
        <Box sx={{ flexGrow: 1, minWidth: 0 }}>
          <Typography variant="h5" component="h1">
            Dashboard
          </Typography>
          {data?.org?.name && (
            <Typography variant="body2" color="text.secondary">
              {data.org.name}
            </Typography>
          )}
        </Box>
        {!isReviewer && (
          <Button
            variant="contained"
            component={RouterLink}
            to="/studio"
            startIcon={<AutoAwesomeOutlinedIcon />}
          >
            Criar post com IA
          </Button>
        )}
      </Box>

      {statsFailure && (
        <Alert severity="warning" sx={{ mb: 3 }}>
          O LinkedIn não devolveu as estatísticas da página
          {statsFailure.share_stats_status ? ` (HTTP ${statsFailure.share_stats_status})` : ''}.{' '}
          {humanizeErrorText(statsFailure.share_stats_error) ||
            'Verifique as permissões do app corporativo em Config IA & APIs.'}
        </Alert>
      )}

      {error && (
        <Alert
          severity="error"
          sx={{ mb: 3 }}
          action={
            <Button color="inherit" size="small" onClick={reload}>
              Tentar novamente
            </Button>
          }
        >
          {error}
        </Alert>
      )}

      {loading && (
        <Box sx={{ mb: 3 }}>
          <Box sx={{ display: 'grid', gridTemplateColumns: KPI_COLUMNS, gap: 2.5 }}>
            {Array.from({ length: 6 }, (_, index) => (
              <Skeleton key={index} variant="rounded" height={128} />
            ))}
          </Box>
          <Typography variant="body2" color="text.secondary" sx={{ mt: 2 }}>
            Carregando dados do LinkedIn e gerando o insight da IA…
          </Typography>
        </Box>
      )}

      {!loading && data && (
        <>
          {!hasLinkedInData ? (
            <Card sx={{ mb: 3 }}>
              <EmptyState
                icon={<RocketLaunchOutlinedIcon sx={{ fontSize: 48 }} />}
                title="Ainda não há dados do LinkedIn"
                description="Quando a página corporativa tiver publicações e estatísticas, os indicadores aparecem aqui."
                action={
                  !isReviewer && (
                    <Button
                      variant="contained"
                      component={RouterLink}
                      to="/studio"
                      startIcon={<AutoAwesomeOutlinedIcon />}
                    >
                      Criar primeiro post
                    </Button>
                  )
                }
              />
            </Card>
          ) : (
            <Box sx={{ display: 'grid', gridTemplateColumns: KPI_COLUMNS, gap: 2.5, mb: 3 }}>
              {statCards.map((card) => (
                <StatCard key={card.label} {...card} />
              ))}
            </Box>
          )}

          <Box
            sx={{
              display: 'grid',
              gridTemplateColumns: { xs: '1fr', lg: '3fr 2fr' },
              gap: 2.5,
              mb: 2.5,
            }}
          >
            <Card>
              <CardContent>
                <Typography variant="h6" component="h2">
                  Desempenho mensal
                </Typography>
                <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>
                  Últimos 12 meses na página corporativa.
                </Typography>
                {monthly.length === 0 ? (
                  <Typography variant="body2" color="text.secondary">
                    Ainda não há histórico mensal de publicações.
                  </Typography>
                ) : (
                  <TableContainer>
                    <Table size="small" aria-label="Desempenho mensal">
                      <TableHead>
                        <TableRow>
                          <TableCell>Mês</TableCell>
                          <TableCell align="right">Impressões</TableCell>
                          <TableCell align="right">Curtidas</TableCell>
                          <TableCell align="right">Comentários</TableCell>
                          <TableCell align="right">Engajamento</TableCell>
                        </TableRow>
                      </TableHead>
                      <TableBody>
                        {monthly.map((row, index) => (
                          <TableRow key={row.period_start ?? index} sx={{ '&:last-child td': { borderBottom: 0 } }}>
                            <TableCell>{formatMonth(row.period_start)}</TableCell>
                            <TableCell align="right">{formatNumber(row.impressions)}</TableCell>
                            <TableCell align="right">{formatNumber(row.likes)}</TableCell>
                            <TableCell align="right">{formatNumber(row.comments)}</TableCell>
                            <TableCell align="right">{formatPercent(row.engagement)}</TableCell>
                          </TableRow>
                        ))}
                      </TableBody>
                    </Table>
                  </TableContainer>
                )}
              </CardContent>
            </Card>

            <Card>
              <CardContent>
                <Typography variant="h6" component="h2">
                  Insight da IA
                </Typography>
                <Box sx={{ mt: 2 }}>
                  <LiteMarkdown text={data.ai_insight || 'Sem insights disponíveis no momento.'} />
                </Box>
              </CardContent>
            </Card>
          </Box>

          <Card>
            <CardContent>
              <Box
                sx={{
                  display: 'flex',
                  flexWrap: 'wrap',
                  alignItems: 'center',
                  gap: 2,
                  mb: 2,
                }}
              >
                <Typography variant="h6" component="h2" sx={{ flexGrow: 1 }}>
                  Pipeline editorial
                </Typography>
                <Button component={RouterLink} to="/posts">
                  Ver posts
                </Button>
              </Box>
              <Box
                sx={{
                  display: 'grid',
                  gridTemplateColumns: { xs: '1fr', sm: 'repeat(3, 1fr)' },
                  gap: 2,
                }}
              >
                <PipelineTile label="Rascunhos" value={pipeline.drafts} icon={<ArticleOutlinedIcon />} />
                <PipelineTile label="Agendados" value={pipeline.scheduled} icon={<ScheduleIcon />} />
                <PipelineTile
                  label="Aguardando aprovação"
                  value={pipeline.pending_approvals}
                  icon={<PendingActionsOutlinedIcon />}
                />
              </Box>
            </CardContent>
          </Card>
        </>
      )}
    </Box>
  );
}
