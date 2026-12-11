import { useState } from 'react';
import {
  Alert,
  Avatar,
  Box,
  Button,
  Card,
  CardContent,
  Chip,
  Dialog,
  DialogActions,
  DialogContent,
  DialogContentText,
  DialogTitle,
  IconButton,
  LinearProgress,
  Snackbar,
  Stack,
  Tab,
  Tabs,
  Tooltip,
  Typography,
} from '@mui/material';
import ArticleOutlinedIcon from '@mui/icons-material/ArticleOutlined';
import AutoAwesomeOutlinedIcon from '@mui/icons-material/AutoAwesomeOutlined';
import DeleteOutlineIcon from '@mui/icons-material/DeleteOutline';
import OpenInNewIcon from '@mui/icons-material/OpenInNew';
import { Link as RouterLink } from 'react-router-dom';
import api, { getApiErrorMessage } from '@/api/client';
import EmptyState from '@/components/EmptyState';
import { FORMAT_LABELS, TONE_LABELS } from '@/constants/studio';
import { useApi } from '@/hooks/useApi';
import { useAuth } from '@/contexts/AuthContext';
import type { PostDraft, PublishedPostsResponse } from '@/types';
import { formatDate, humanizeErrorText, toMediaSrc } from '@/utils/format';

type TabKey = 'drafts' | 'published';

interface Notice {
  type: 'success' | 'error';
  text: string;
}

function ClampedText({ text, lines = 5 }: { text: string; lines?: number }) {
  const [expanded, setExpanded] = useState(false);
  const isLong = text.length > 420;

  return (
    <Box>
      <Typography
        component="div"
        variant="body2"
        sx={{
          whiteSpace: 'pre-wrap',
          color: 'text.secondary',
          ...(isLong && !expanded
            ? {
                display: '-webkit-box',
                WebkitLineClamp: lines,
                WebkitBoxOrient: 'vertical',
                overflow: 'hidden',
              }
            : {}),
        }}
      >
        {text || 'Sem texto.'}
      </Typography>
      {isLong && (
        <Button
          size="small"
          sx={{ mt: 0.5, px: 0, minWidth: 0 }}
          onClick={() => setExpanded((value) => !value)}
        >
          {expanded ? 'Mostrar menos' : 'Mostrar mais'}
        </Button>
      )}
    </Box>
  );
}

export default function Posts() {
  const { role } = useAuth();
  const isReviewer = role === 'reviewer';
  const [tab, setTab] = useState<TabKey>('drafts');
  const drafts = useApi<PostDraft[]>('/api/posts/drafts', { enabled: tab === 'drafts' });
  const published = useApi<PublishedPostsResponse>('/api/posts/published', {
    enabled: tab === 'published',
  });

  const [pendingDelete, setPendingDelete] = useState<PostDraft | null>(null);
  const [deleting, setDeleting] = useState(false);
  const [notice, setNotice] = useState<Notice | null>(null);

  const confirmDelete = async () => {
    if (!pendingDelete) return;
    setDeleting(true);
    try {
      await api.delete(`/api/posts/drafts/${pendingDelete.id}`);
      setNotice({ type: 'success', text: 'Rascunho excluído.' });
      drafts.reload();
    } catch (err) {
      setNotice({ type: 'error', text: getApiErrorMessage(err, 'Não foi possível excluir o rascunho.') });
    } finally {
      setDeleting(false);
      setPendingDelete(null);
    }
  };

  const busy = tab === 'drafts' ? drafts.loading : published.loading;
  const loadError = tab === 'drafts' ? drafts.error : published.error;
  const retry = () => (tab === 'drafts' ? drafts.reload() : published.reload());

  return (
    <Box>
      <Box sx={{ display: 'flex', flexWrap: 'wrap', alignItems: 'flex-end', gap: 2, mb: 3 }}>
        <Box sx={{ flexGrow: 1, minWidth: 0 }}>
          <Typography variant="h5" component="h1">
            Posts
          </Typography>
          <Typography variant="body2" color="text.secondary" sx={{ mt: 0.5 }}>
            Rascunhos criados no Estúdio IA e publicações da página corporativa.
          </Typography>
        </Box>
        {!isReviewer && (
          <Button
            variant="contained"
            component={RouterLink}
            to="/studio"
            startIcon={<AutoAwesomeOutlinedIcon />}
          >
            Novo post com IA
          </Button>
        )}
      </Box>

      <Box sx={{ borderBottom: 1, borderColor: 'divider', mb: 3 }}>
        <Tabs value={tab} onChange={(_event, next: TabKey) => setTab(next)}>
          <Tab value="drafts" label="Rascunhos" />
          <Tab value="published" label="Publicados" />
        </Tabs>
      </Box>

      {busy && <LinearProgress aria-label="Carregando" sx={{ mb: 2, borderRadius: 1 }} />}

      {loadError && (
        <Alert
          severity="error"
          sx={{ mb: 3 }}
          action={
            <Button color="inherit" size="small" onClick={retry}>
              Tentar novamente
            </Button>
          }
        >
          {loadError}
        </Alert>
      )}

      {tab === 'drafts' && (
        <DraftsList
          drafts={drafts.data ?? []}
          loading={drafts.loading && drafts.data === null}
          canDelete={!isReviewer}
          onDelete={setPendingDelete}
        />
      )}

      {tab === 'published' && (
        <PublishedList response={published.data} loading={published.loading && published.data === null} />
      )}

      <Dialog
        open={pendingDelete !== null}
        onClose={() => {
          if (!deleting) setPendingDelete(null);
        }}
      >
        <DialogTitle>Excluir rascunho?</DialogTitle>
        <DialogContent>
          <DialogContentText>
            O rascunho “{pendingDelete?.topic}” será removido. Esta ação não pode ser desfeita.
          </DialogContentText>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setPendingDelete(null)} disabled={deleting}>
            Cancelar
          </Button>
          <Button color="error" variant="contained" onClick={confirmDelete} disabled={deleting}>
            Excluir
          </Button>
        </DialogActions>
      </Dialog>

      <Snackbar
        open={notice !== null}
        autoHideDuration={4000}
        onClose={() => setNotice(null)}
        anchorOrigin={{ vertical: 'bottom', horizontal: 'center' }}
      >
        <Alert
          severity={notice?.type ?? 'success'}
          variant="filled"
          onClose={() => setNotice(null)}
        >
          {notice?.text ?? ''}
        </Alert>
      </Snackbar>
    </Box>
  );
}

function DraftsList({
  drafts,
  loading,
  canDelete,
  onDelete,
}: {
  drafts: PostDraft[];
  loading: boolean;
  canDelete: boolean;
  onDelete: (draft: PostDraft) => void;
}) {
  if (loading) {
    return (
      <Stack spacing={2}>
        {Array.from({ length: 3 }, (_, index) => (
          <Card key={index}>
            <CardContent>
              <Typography variant="body2" color="text.secondary">
                Carregando rascunhos…
              </Typography>
            </CardContent>
          </Card>
        ))}
      </Stack>
    );
  }

  if (drafts.length === 0) {
    return (
      <Card>
        <EmptyState
          icon={<ArticleOutlinedIcon sx={{ fontSize: 48 }} />}
          title="Nenhum rascunho ainda"
          description="Posts gerados no Estúdio IA ficam salvos aqui como rascunhos."
          action={
            canDelete && (
              <Button variant="contained" component={RouterLink} to="/studio">
                Gerar post com IA
              </Button>
            )
          }
        />
      </Card>
    );
  }

  return (
    <Stack spacing={2}>
      {drafts.map((draft) => {
        const mediaSrc = toMediaSrc(draft.image_base64);
        return (
          <Card key={draft.id}>
            <CardContent>
              <Box sx={{ display: 'flex', gap: 2, alignItems: 'flex-start' }}>
                <Box sx={{ flexGrow: 1, minWidth: 0 }}>
                  <Box
                    sx={{
                      display: 'flex',
                      flexWrap: 'wrap',
                      alignItems: 'baseline',
                      gap: 1,
                      mb: 1,
                    }}
                  >
                    <Typography variant="subtitle1" component="h2" sx={{ fontWeight: 600 }}>
                      {draft.topic || 'Sem tema'}
                    </Typography>
                    <Typography variant="caption" color="text.disabled">
                      {formatDate(draft.created_at)}
                    </Typography>
                  </Box>
                  <Stack direction="row" spacing={1} sx={{ mb: 1.5, flexWrap: 'wrap', gap: 0.75 }}>
                    <Chip size="small" label={FORMAT_LABELS[draft.format_type] ?? draft.format_type} />
                    <Chip size="small" label={TONE_LABELS[draft.tone] ?? draft.tone} />
                  </Stack>
                  <ClampedText text={draft.post_text} lines={4} />
                </Box>

                {mediaSrc && (
                  <Avatar
                    variant="square"
                    src={mediaSrc}
                    alt=""
                    sx={{ width: 56, height: 56, borderRadius: 1.5, flexShrink: 0 }}
                  />
                )}

                {canDelete && (
                  <Tooltip title="Excluir rascunho">
                    <IconButton
                      aria-label="Excluir rascunho"
                      onClick={() => onDelete(draft)}
                      sx={{ flexShrink: 0 }}
                    >
                      <DeleteOutlineIcon />
                    </IconButton>
                  </Tooltip>
                )}
              </Box>
            </CardContent>
          </Card>
        );
      })}
    </Stack>
  );
}

function PublishedList({
  response,
  loading,
}: {
  response: PublishedPostsResponse | null;
  loading: boolean;
}) {
  if (loading) {
    return (
      <Card>
        <CardContent>
          <Typography variant="body2" color="text.secondary">
            Carregando publicações do LinkedIn…
          </Typography>
        </CardContent>
      </Card>
    );
  }

  if (!response) return null;

  return (
    <Stack spacing={2}>
      {!response.linkedin_ok && (
        <Alert severity="warning">
          O LinkedIn não devolveu as publicações da página
          {response.diagnostics?.status ? ` (HTTP ${response.diagnostics.status})` : ''}.
          {response.diagnostics?.error ? ` ${humanizeErrorText(response.diagnostics.error)}` : ''}
        </Alert>
      )}

      {response.posts.length === 0 ? (
        <Card>
          <EmptyState
            icon={<ArticleOutlinedIcon sx={{ fontSize: 48 }} />}
            title="Nenhuma publicação encontrada"
            description="Os posts publicados na página corporativa aparecem aqui."
          />
        </Card>
      ) : (
        response.posts.map((post, index) => (
          <Card key={post.urn || index}>
            <CardContent>
              <Box
                sx={{
                  display: 'flex',
                  flexWrap: 'wrap',
                  alignItems: 'baseline',
                  gap: 1,
                  mb: 1.5,
                }}
              >
                <Typography variant="caption" color="text.disabled">
                  {formatDate(post.created_at)}
                </Typography>
                {post.lifecycle_state !== 'PUBLISHED' && (
                  <Chip size="small" label={post.lifecycle_state} />
                )}
              </Box>
              <ClampedText text={post.text} lines={6} />
              {post.url && (
                <Button
                  size="small"
                  component="a"
                  href={post.url}
                  target="_blank"
                  rel="noopener noreferrer"
                  endIcon={<OpenInNewIcon />}
                  sx={{ mt: 1.5 }}
                >
                  Abrir no LinkedIn
                </Button>
              )}
            </CardContent>
          </Card>
        ))
      )}
    </Stack>
  );
}
