import { useEffect, useState } from 'react';
import {
  Alert,
  Box,
  Button,
  Card,
  CardContent,
  CircularProgress,
  Stack,
  TextField,
  Typography,
} from '@mui/material';
import api, { getApiErrorMessage } from '@/api/client';
import { useApi } from '@/hooks/useApi';
import { useAuth } from '@/contexts/AuthContext';
import type { BrandDNA, OrgAdmin, OrgData, OrgResponse } from '@/types';
import { formatNumber } from '@/utils/format';

interface Notice {
  type: 'success' | 'error';
  text: string;
}

function localizedText(source: { localized?: Record<string, string> } | null | undefined, locale: string): string {
  if (!source?.localized) return '—';
  return source.localized[locale] || source.localized['en_US'] || '—';
}

function AdminName(admin: OrgAdmin): string {
  const first = admin['roleAssignee~']?.firstName?.localized;
  const last = admin['roleAssignee~']?.lastName?.localized;
  if (!first || !last) return '—';
  return `${first['pt_BR'] || first['en_US'] || '—'} ${last['pt_BR'] || last['en_US'] || '—'}`;
}

function AdminInitials(admin: OrgAdmin): string {
  const first = admin['roleAssignee~']?.firstName?.localized;
  const last = admin['roleAssignee~']?.lastName?.localized;
  const f = first?.['pt_BR'] || first?.['en_US'] || '';
  const l = last?.['pt_BR'] || last?.['en_US'] || '';
  return ((f[0] || '') + (l[0] || '')).toUpperCase() || 'A';
}

export default function Org() {
  const { role } = useAuth();
  const isReviewer = role === 'reviewer';

  const org = useApi<OrgResponse>('/api/org');
  const dna = useApi<BrandDNA>('/api/brand/dna');

  const [form, setForm] = useState<BrandDNA>({
    company_name: '',
    website_url: '',
    industry: '',
    target_audience: '',
    tone_of_voice: '',
    core_services: '',
    differentials: '',
    content_pillars: '',
  });
  const [saving, setSaving] = useState(false);
  const [notice, setNotice] = useState<Notice | null>(null);

  useEffect(() => {
    if (dna.data) setForm(dna.data);
  }, [dna.data]);

  const handleSave = async () => {
    setSaving(true);
    try {
      await api.post('/api/brand/dna', form);
      setNotice({ type: 'success', text: 'Brand DNA salvo e persistido com sucesso no banco de dados.' });
      dna.reload();
    } catch (err) {
      setNotice({ type: 'error', text: getApiErrorMessage(err, 'Não foi possível salvar o Brand DNA.') });
    } finally {
      setSaving(false);
    }
  };

  const busy = org.loading;
  const error = org.error;

  const orgInfo: OrgData | undefined = org.data?.org?.data;

  return (
    <Box>
      <Box sx={{ mb: 3.5 }}>
        <Typography variant="h5" component="h1">
          Organização
        </Typography>
        <Typography variant="body2" color="text.secondary" sx={{ mt: 0.5 }}>
          Detalhes da página corporativa e administradores.
        </Typography>
      </Box>

      {error && (
        <Alert severity="error" sx={{ mb: 3 }}>
          {error}
        </Alert>
      )}

      {busy && (
        <Box sx={{ display: 'flex', justifyContent: 'center', py: 6 }}>
          <CircularProgress />
        </Box>
      )}

      {!busy && !error && org.data && (
        <Box sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr', lg: '1fr 1fr' }, gap: 2.5, mb: 2.5 }}>
          <Card>
            <CardContent>
              <Typography variant="h6" component="h2" sx={{ mb: 2 }}>
                Detalhes da Página
              </Typography>
              {orgInfo ? (
                <Box>
                  <Box sx={{ display: 'flex', justifyContent: 'space-between', py: 0.75, borderBottom: 1, borderColor: 'divider' }}>
                    <Typography variant="body2" color="text.secondary">
                      Nome
                    </Typography>
                    <Typography variant="body2">{orgInfo.localizedName || '—'}</Typography>
                  </Box>
                  <Box sx={{ display: 'flex', justifyContent: 'space-between', py: 0.75, borderBottom: 1, borderColor: 'divider' }}>
                    <Typography variant="body2" color="text.secondary">
                      Vanity URL
                    </Typography>
                    <Typography variant="body2">linkedin.com/company/{orgInfo.vanityName || '—'}</Typography>
                  </Box>
                  <Box sx={{ display: 'flex', justifyContent: 'space-between', py: 0.75, borderBottom: 1, borderColor: 'divider' }}>
                    <Typography variant="body2" color="text.secondary">
                      Descrição
                    </Typography>
                    <Typography variant="body2">{localizedText(orgInfo.description, 'pt_BR')}</Typography>
                  </Box>
                  <Box sx={{ display: 'flex', justifyContent: 'space-between', py: 0.75, borderBottom: 1, borderColor: 'divider' }}>
                    <Typography variant="body2" color="text.secondary">
                      Website
                    </Typography>
                    <Typography variant="body2">{orgInfo.websiteUrl || '—'}</Typography>
                  </Box>
                  <Box sx={{ display: 'flex', justifyContent: 'space-between', py: 0.75 }}>
                    <Typography variant="body2" color="text.secondary">
                      ID
                    </Typography>
                    <Typography variant="body2">{formatNumber(Number(orgInfo.id) || 0)}</Typography>
                  </Box>
                </Box>
              ) : (
                <Typography variant="body2" color="text.secondary">
                  Dados da organização indisponíveis.
                </Typography>
              )}
            </CardContent>
          </Card>

          <Card>
            <CardContent>
              <Typography variant="h6" component="h2" sx={{ mb: 2 }}>
                Administradores
              </Typography>
              {org.data?.admins?.data?.elements?.length ? (
                <Stack spacing={1}>
                  {org.data.admins.data.elements!.map((admin, index) => (
                    <Box key={index} sx={{ display: 'flex', alignItems: 'center', gap: 1.5 }}>
                      <Box
                        sx={{
                          width: 36,
                          height: 36,
                          borderRadius: '50%',
                          bgcolor: 'primary.main',
                          color: 'black',
                          display: 'flex',
                          alignItems: 'center',
                          justifyContent: 'center',
                          fontWeight: 700,
                        }}
                      >
                        {AdminInitials(admin)}
                      </Box>
                      <Box>
                        <Typography variant="body1" component="div">
                          {AdminName(admin)}
                        </Typography>
                        <Typography variant="caption" color="text.disabled">
                          Administrador
                        </Typography>
                      </Box>
                    </Box>
                  ))}
                </Stack>
              ) : (
                <Typography variant="body2" color="text.secondary">
                  Nenhum administrador encontrado.
                </Typography>
              )}
            </CardContent>
          </Card>
        </Box>
      )}

      <Card>
        <CardContent>
          <Typography variant="h6" component="h2" sx={{ mb: 1 }}>
            ⚙️ Configurações Dinâmicas do Brand DNA (Zero Hardcode)
          </Typography>
          {dna.error && (
            <Alert severity="error" sx={{ mb: 2 }}>
              {dna.error}
            </Alert>
          )}
          {!dna.loading && dna.data && (
            <Stack spacing={2}>
              <TextField label="Nome da empresa" value={form.company_name ?? ''} onChange={(e) => setForm({ ...form, company_name: e.target.value })} disabled={isReviewer} fullWidth />
              <TextField label="URL do site" value={form.website_url ?? ''} onChange={(e) => setForm({ ...form, website_url: e.target.value })} disabled={isReviewer} fullWidth />
              <TextField label="Indústria" value={form.industry ?? ''} onChange={(e) => setForm({ ...form, industry: e.target.value })} disabled={isReviewer} fullWidth />
              <TextField label="Público-alvo" value={form.target_audience ?? ''} onChange={(e) => setForm({ ...form, target_audience: e.target.value })} disabled={isReviewer} fullWidth />
              <TextField label="Tom de voz" value={form.tone_of_voice ?? ''} onChange={(e) => setForm({ ...form, tone_of_voice: e.target.value })} disabled={isReviewer} fullWidth />
              <TextField label="Serviços principais" value={form.core_services ?? ''} onChange={(e) => setForm({ ...form, core_services: e.target.value })} disabled={isReviewer} multiline minRows={2} fullWidth />
              <TextField label="Diferenciais" value={form.differentials ?? ''} onChange={(e) => setForm({ ...form, differentials: e.target.value })} disabled={isReviewer} multiline minRows={2} fullWidth />
              <TextField label="Pilares de conteúdo" value={form.content_pillars ?? ''} onChange={(e) => setForm({ ...form, content_pillars: e.target.value })} disabled={isReviewer} multiline minRows={2} fullWidth />
            </Stack>
          )}
          <Button variant="contained" onClick={handleSave} disabled={saving || isReviewer || !dna.data}>
            💾 Salvar & Persistir Brand DNA no Banco
          </Button>
          {notice && (
            <Alert severity={notice.type === 'success' ? 'success' : 'error'} sx={{ mt: 2 }}>
              {notice.text}
            </Alert>
          )}
        </CardContent>
      </Card>
    </Box>
  );
}
