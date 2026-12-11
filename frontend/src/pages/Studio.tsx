import { useState } from 'react';
import type { FormEvent } from 'react';
import {
  Alert,
  Box,
  Button,
  Card,
  CardContent,
  Chip,
  FormControlLabel,
  LinearProgress,
  MenuItem,
  Snackbar,
  Stack,
  Switch,
  TextField,
  Typography,
} from '@mui/material';
import ContentCopyOutlinedIcon from '@mui/icons-material/ContentCopyOutlined';
import AutoAwesomeOutlinedIcon from '@mui/icons-material/AutoAwesomeOutlined';
import api, { getApiErrorMessage } from '@/api/client';
import { FORMAT_OPTIONS, MEDIA_OPTIONS, TONE_OPTIONS } from '@/constants/studio';
import { useAuth } from '@/contexts/AuthContext';
import type { GeneratePostResponse } from '@/types';
import { isVideoMime, toMediaSrc } from '@/utils/format';

interface Notice {
  type: 'success' | 'error';
  text: string;
}

export default function Studio() {
  const { role } = useAuth();
  const isReviewer = role === 'reviewer';

  const [topic, setTopic] = useState('');
  const [format, setFormat] = useState<string>(FORMAT_OPTIONS[0].value);
  const [tone, setTone] = useState<string>(TONE_OPTIONS[0].value);
  const [mediaType, setMediaType] = useState<string>('image');
  const [webResearch, setWebResearch] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [result, setResult] = useState<GeneratePostResponse | null>(null);
  const [editedText, setEditedText] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<Notice | null>(null);

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const cleanTopic = topic.trim();
    if (!cleanTopic || submitting || isReviewer) return;

    setSubmitting(true);
    setError(null);
    setResult(null);
    try {
      const res = await api.post<GeneratePostResponse>('/api/ai/generate-post', {
        topic: cleanTopic,
        format_type: format,
        tone,
        media_type: mediaType,
        web_research: webResearch,
      });
      if (!res.data?.content) {
        setError('A IA não devolveu texto para este tema. Tente reformular e gerar novamente.');
        return;
      }
      setResult(res.data);
      setEditedText(res.data.content);
    } catch (err) {
      setError(getApiErrorMessage(err, 'Não foi possível gerar o post. Tente novamente.'));
    } finally {
      setSubmitting(false);
    }
  };

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(editedText);
      setNotice({ type: 'success', text: 'Texto copiado para a área de transferência.' });
    } catch {
      setNotice({ type: 'error', text: 'Não foi possível copiar. Selecione o texto e copie manualmente.' });
    }
  };

  const mediaSrc = toMediaSrc(result?.image_base64, result?.image_mime);
  const formDisabled = submitting;

  return (
    <Box>
      <Box sx={{ mb: 3.5 }}>
        <Typography variant="h5" component="h1">
          Estúdio IA
        </Typography>
        <Typography variant="body2" color="text.secondary" sx={{ mt: 0.5 }}>
          Gere o texto e o criativo visual do próximo post. O resultado é salvo como rascunho em Posts.
        </Typography>
      </Box>

      {isReviewer && (
        <Alert severity="info" sx={{ mb: 3 }}>
          Modo Revisão (somente leitura): a geração de posts é restrita ao administrador.
        </Alert>
      )}

      {error && <Alert severity="error" sx={{ mb: 3 }}>{error}</Alert>}

      <Card>
        <CardContent>
          <Box component="form" onSubmit={handleSubmit} noValidate>
            <Box
              sx={{
                display: 'grid',
                gridTemplateColumns: { xs: '1fr', md: 'repeat(2, 1fr)' },
                gap: 3,
              }}
            >
              <Box sx={{ gridColumn: { md: '1 / -1' } }}>
                <TextField
                  label="Tema do post"
                  placeholder="Ex.: como a computação de borda reduz custos na indústria"
                  fullWidth
                  required
                  multiline
                  minRows={2}
                  value={topic}
                  onChange={(event) => setTopic(event.target.value)}
                  disabled={formDisabled}
                />
              </Box>

              <TextField
                select
                label="Estrutura do post"
                fullWidth
                value={format}
                onChange={(event) => setFormat(event.target.value)}
                disabled={formDisabled}
              >
                {FORMAT_OPTIONS.map((option) => (
                  <MenuItem key={option.value} value={option.value}>
                    {option.label}
                  </MenuItem>
                ))}
              </TextField>

              <TextField
                select
                label="Tom editorial"
                fullWidth
                value={tone}
                onChange={(event) => setTone(event.target.value)}
                disabled={formDisabled}
              >
                {TONE_OPTIONS.map((option) => (
                  <MenuItem key={option.value} value={option.value}>
                    {option.label}
                  </MenuItem>
                ))}
              </TextField>

              <TextField
                select
                label="Criativo visual"
                fullWidth
                value={mediaType}
                onChange={(event) => setMediaType(event.target.value)}
                disabled={formDisabled}
              >
                {MEDIA_OPTIONS.map((option) => (
                  <MenuItem key={option.value} value={option.value}>
                    {option.label}
                  </MenuItem>
                ))}
              </TextField>

              <Box sx={{ display: 'flex', alignItems: 'center' }}>
                <FormControlLabel
                  control={
                    <Switch
                      checked={webResearch}
                      onChange={(event) => setWebResearch(event.target.checked)}
                      disabled={formDisabled}
                    />
                  }
                  label="Pesquisar na web antes de gerar"
                />
              </Box>
            </Box>

            {submitting && <LinearProgress sx={{ mt: 3, borderRadius: 1 }} />}

            <Stack
              direction="row"
              spacing={1.5}
              alignItems="center"
              sx={{ mt: 3, flexWrap: 'wrap', gap: 1 }}
            >
              <Button
                type="submit"
                variant="contained"
                size="large"
                disabled={submitting || !topic.trim() || isReviewer}
                startIcon={
                  submitting ? undefined : <AutoAwesomeOutlinedIcon />
                }
              >
                {submitting ? 'Gerando com IA…' : 'Gerar post com IA'}
              </Button>
              <Typography variant="body2" color="text.secondary">
                {submitting
                  ? 'Isso pode levar de 10 a 25 segundos.'
                  : 'Gera o texto e a imagem com a IA. Pode levar de 10 a 25 segundos.'}
              </Typography>
            </Stack>
          </Box>
        </CardContent>
      </Card>

      {result && (
        <Box
          sx={{
            display: 'grid',
            gridTemplateColumns: { xs: '1fr', lg: mediaSrc ? '1.25fr 0.75fr' : '1fr' },
            gap: 2.5,
            mt: 3,
          }}
        >
          <Card>
            <CardContent>
              <Box
                sx={{
                  display: 'flex',
                  flexWrap: 'wrap',
                  alignItems: 'center',
                  gap: 1.5,
                  mb: 2,
                }}
              >
                <Typography variant="h6" component="h2" sx={{ flexGrow: 1 }}>
                  Texto gerado
                </Typography>
                <Button
                  size="small"
                  variant="outlined"
                  startIcon={<ContentCopyOutlinedIcon />}
                  onClick={handleCopy}
                >
                  Copiar texto
                </Button>
              </Box>
              <TextField
                fullWidth
                multiline
                minRows={10}
                value={editedText}
                onChange={(event) => setEditedText(event.target.value)}
              />
              <Stack direction="row" spacing={1} sx={{ mt: 2, flexWrap: 'wrap', gap: 1 }}>
                {result.model && <Chip size="small" label={`Modelo: ${result.model}`} />}
                {result.draft_id && (
                  <Chip size="small" color="success" variant="outlined" label={`Rascunho #${result.draft_id} salvo`} />
                )}
              </Stack>
            </CardContent>
          </Card>

          {mediaSrc &&
            (isVideoMime(result.image_mime) ? (
              <Card>
                <CardContent>
                  <Typography variant="h6" component="h2" sx={{ mb: 2 }}>
                    Criativo visual
                  </Typography>
                  <video
                    controls
                    src={mediaSrc}
                    style={{ width: '100%', borderRadius: 12, display: 'block' }}
                  />
                </CardContent>
              </Card>
            ) : (
              <Card>
                <CardContent>
                  <Typography variant="h6" component="h2" sx={{ mb: 2 }}>
                    Criativo visual
                  </Typography>
                  <img
                    src={mediaSrc}
                    alt="Criativo visual gerado por IA para o post"
                    style={{ width: '100%', height: 'auto', borderRadius: 12, display: 'block' }}
                  />
                </CardContent>
              </Card>
            ))}
        </Box>
      )}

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
