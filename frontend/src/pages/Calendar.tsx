import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import type { FormEvent } from 'react';
import {
  Alert,
  Box,
  Button,
  Card,
  CardContent,
  Chip,
  CircularProgress,
  Dialog,
  DialogActions,
  DialogContent,
  DialogContentText,
  DialogTitle,
  Stack,
  TextField,
  Typography,
} from '@mui/material';
import CalendarMonthOutlinedIcon from '@mui/icons-material/CalendarMonthOutlined';
import api, { getApiErrorMessage } from '@/api/client';
import { useApi } from '@/hooks/useApi';
import { useAuth } from '@/contexts/AuthContext';
import type { ScheduledPost, WeeklyPackItem } from '@/types';
import EmptyState from '@/components/EmptyState';
import { formatDate } from '@/utils/format';

interface Notice {
  type: 'success' | 'error';
  text: string;
}

interface PendingCancel {
  id: number;
  topic: string;
}

export default function Calendar() {
  const { role } = useAuth();
  const isReviewer = role === 'reviewer';
  const navigate = useNavigate();

  const scheduled = useApi<ScheduledPost[]>('/api/posts/scheduled');
  const [topic, setTopic] = useState('');
  const [datetime, setDatetime] = useState('');
  const [text, setText] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [notice, setNotice] = useState<Notice | null>(null);
  const [pendingCancel, setPendingCancel] = useState<PendingCancel | null>(null);
  const [cancelling, setCancelling] = useState(false);
  const [weeklyItems, setWeeklyItems] = useState<WeeklyPackItem[] | null>(null);
  const [weeklyBusy, setWeeklyBusy] = useState(false);

  const handleSchedule = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!datetime || !text.trim()) return;
    setSubmitting(true);
    try {
      await api.post('/api/posts/schedule', {
        topic: topic.trim() || 'Post Agendado',
        text: text.trim(),
        scheduled_at: datetime,
      });
      setNotice({ type: 'success', text: 'Post agendado com sucesso!' });
      setTopic('');
      setText('');
      scheduled.reload();
    } catch (err) {
      setNotice({ type: 'error', text: getApiErrorMessage(err, 'Não foi possível agendar o post.') });
    } finally {
      setSubmitting(false);
    }
  };

  const handleGenerateWeeklyPack = async () => {
    setWeeklyBusy(true);
    try {
      const res = await api.post<{ ok: boolean; count?: number; items?: WeeklyPackItem[]; message?: string }>(
        '/api/ai/weekly-pack',
        null,
        { params: { posts_count: 3 } },
      );
      setWeeklyItems(res.data?.items ?? []);
      setNotice({ type: 'success', text: res.data?.message ?? 'Semana editorial gerada.' });
    } catch (err) {
      setNotice({ type: 'error', text: getApiErrorMessage(err, 'Não foi possível gerar a semana editorial.') });
    } finally {
      setWeeklyBusy(false);
    }
  };

  const handleApproveAndSchedule = async (item: WeeklyPackItem) => {
    try {
      await api.post('/api/posts/schedule', {
        topic: item.topic,
        text: item.content,
        scheduled_at: item.suggested_datetime,
        media_type: 'image',
      });
      setNotice({ type: 'success', text: `Post de ${item.day_label} agendado!` });
    } catch (err) {
      setNotice({ type: 'error', text: getApiErrorMessage(err, 'Não foi possível agendar o post da semana.') });
    }
  };

  const confirmCancel = async () => {
    if (!pendingCancel) return;
    setCancelling(true);
    try {
      await api.delete(`/api/posts/scheduled/${pendingCancel.id}`);
      setNotice({ type: 'success', text: 'Agendamento cancelado.' });
      scheduled.reload();
    } catch (err) {
      setNotice({ type: 'error', text: getApiErrorMessage(err, 'Não foi possível cancelar o agendamento.') });
    } finally {
      setCancelling(false);
      setPendingCancel(null);
    }
  };

  const busy = scheduled.loading;
  const error = scheduled.error;

  return (
    <Box>
      <Box sx={{ mb: 3.5 }}>
        <Typography variant="h5" component="h1">
          Calendário Editorial & Agendamento
        </Typography>
        <Typography variant="body2" color="text.secondary" sx={{ mt: 0.5 }}>
          A fila de publicação e a semana editorial (mix 70/20/10) ficam aqui.
        </Typography>
      </Box>

      {notice && (
        <Alert severity={notice.type === 'success' ? 'success' : 'error'} sx={{ mb: 3 }} onClose={() => setNotice(null)}>
          {notice.text}
        </Alert>
      )}

      <Box sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr', lg: '2fr 1fr' }, gap: 2.5, mb: 3 }}>
        <Card>
          <CardContent>
            <Typography variant="h6" component="h2" sx={{ mb: 2 }}>
              Agendar Novo Post
            </Typography>
            <Box component="form" onSubmit={handleSchedule} noValidate>
              <Stack spacing={2}>
                <TextField
                  label="Tópico (opcional)"
                  placeholder="Ex.: Artigo Edge AI sobre NR-12"
                  value={topic}
                  onChange={(event) => setTopic(event.target.value)}
                  disabled={isReviewer}
                  sx={{ maxWidth: 360 }}
                />
                <TextField
                  label="Data e horário"
                  type="datetime-local"
                  value={datetime}
                  onChange={(event) => setDatetime(event.target.value)}
                  required
                  disabled={isReviewer}
                  InputLabelProps={{ shrink: true }}
                />
                <TextField
                  label="Conteúdo do post"
                  multiline
                  minRows={4}
                  value={text}
                  onChange={(event) => setText(event.target.value)}
                  required
                  disabled={isReviewer}
                />
              </Stack>
              <Button type="submit" variant="contained" disabled={submitting || isReviewer || !datetime || !text.trim()} sx={{ mt: 2 }}>
                Agendar
              </Button>
            </Box>
          </CardContent>
        </Card>

        <Card>
          <CardContent>
            <Typography variant="h6" component="h2" sx={{ mb: 2 }}>
              ⚡ Marketing Ativo — Semana Editorial (3 Posts)
            </Typography>
            <Button
              variant="outlined"
              startIcon={<CalendarMonthOutlinedIcon />}
              disabled={weeklyBusy || isReviewer}
              onClick={handleGenerateWeeklyPack}
            >
              {weeklyBusy ? 'Gerando…' : 'Gerar Semana Editorial (3 Posts)'}
            </Button>
            <Typography variant="body2" color="text.secondary" sx={{ mt: 1 }}>
              Gera 3 posts no mix 70/20/10 e cada um pode ser aberto no Estúdio ou agendado.
            </Typography>
            {weeklyItems && weeklyItems.length > 0 && (
              <Stack spacing={1} sx={{ mt: 2 }}>
                {weeklyItems.map((item, index) => (
                  <Box key={index} sx={{ border: 1, borderColor: 'divider', borderRadius: 1, p: 1 }}>
                    <Typography variant="subtitle2" component="div">
                      {item.day_label} · {item.mix_label}
                    </Typography>
                    <Typography variant="caption" color="text.secondary">
                      Nota: {item.quality_score}/10
                    </Typography>
                    <Typography variant="body2" sx={{ mt: 0.5, whiteSpace: 'pre-wrap' }}>
                      {item.content}
                    </Typography>
                    <Stack direction="row" spacing={1} sx={{ mt: 1 }}>
                      <Button size="small" onClick={() => navigate('/studio')} disabled={isReviewer}>
                        Abrir no Estúdio
                      </Button>
                      <Button size="small" variant="contained" disabled={isReviewer} onClick={() => handleApproveAndSchedule(item)}>
                        Aprovar e Agendar
                      </Button>
                    </Stack>
                  </Box>
                ))}
              </Stack>
            )}
          </CardContent>
        </Card>
      </Box>

      <Card>
        <CardContent>
          <Typography variant="h6" component="h2" sx={{ mb: 2 }}>
            Posts Agendados (Fila de Publicação)
          </Typography>
          {busy && <CircularProgress sx={{ mb: 2 }} />}
          {error && (
            <Alert severity="error" sx={{ mb: 2 }}>
              {error}
            </Alert>
          )}
          {!busy && !error && (scheduled.data?.length ?? 0) === 0 && (
            <EmptyState
              icon={<CalendarMonthOutlinedIcon sx={{ fontSize: 48 }} />}
              title="Nenhum post agendado"
              description="Posts agendados pela agenda aparecem aqui."
            />
          )}
          <Stack spacing={1.5}>
            {(scheduled.data ?? []).map((post) => (
              <Box key={post.id} sx={{ border: 1, borderColor: 'divider', borderRadius: 1, p: 1.5 }}>
                <Box sx={{ display: 'flex', flexWrap: 'wrap', alignItems: 'baseline', gap: 1 }}>
                  <Typography variant="subtitle1" component="div" sx={{ fontWeight: 600 }}>
                    {post.topic || 'Sem tópico'}
                  </Typography>
                  <Typography variant="caption" color="text.disabled">
                    {formatDate(post.scheduled_at)}
                  </Typography>
                  <Chip size="small" label={post.status.toUpperCase()} color={post.status === 'published' ? 'success' : post.status === 'failed' ? 'error' : 'default'} />
                </Box>
                <Typography variant="body2" color="text.secondary" sx={{ mt: 0.5 }}>
                  {post.post_text ? `${post.post_text.substring(0, 120)}${post.post_text.length > 120 ? '…' : ''}` : 'Sem conteúdo.'}
                </Typography>
                {post.status === 'pending' && !isReviewer && (
                  <Button size="small" color="error" onClick={() => setPendingCancel({ id: post.id, topic: post.topic })}>
                    Cancelar Agendamento
                  </Button>
                )}
              </Box>
            ))}
          </Stack>
        </CardContent>
      </Card>

      <Dialog open={pendingCancel !== null} onClose={() => !cancelling && setPendingCancel(null)}>
        <DialogTitle>Cancelar agendamento?</DialogTitle>
        <DialogContent>
          <DialogContentText>
            Deseja cancelar o agendamento de “{pendingCancel?.topic}”? Esta ação não pode ser desfeita.
          </DialogContentText>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setPendingCancel(null)} disabled={cancelling}>
            Voltar
          </Button>
          <Button color="error" variant="contained" onClick={confirmCancel} disabled={cancelling}>
            Cancelar
          </Button>
        </DialogActions>
      </Dialog>
    </Box>
  );
}
