import { useEffect, useState } from 'react';
import {
  Alert,
  Box,
  Button,
  Card,
  CardContent,
  CircularProgress,
  Stack,
  Switch,
  TextField,
  Typography,
} from '@mui/material';
import api, { getApiErrorMessage } from '@/api/client';
import { useApi } from '@/hooks/useApi';
import { useAuth } from '@/contexts/AuthContext';
import type {
  AIModelsResponse,
  LinkedInConfigResponse,
  PersonalLinkedInConfigResponse,
  TelegramConfigResponse,
} from '@/types';

function StatusLine({ configured, masked }: { configured: boolean | undefined; masked?: string }) {
  if (configured === undefined) return null;
  return (
    <Typography variant="caption" sx={{ color: configured ? 'success.main' : 'warning.main' }}>
      {configured ? `✅ ${masked || 'Configurada'}` : '⚠️ Não configurado'}
    </Typography>
  );
}

// ── Seção: Modelos de IA & API Keys ─────────────────────────────────────────

function AIModelsSection() {
  const { role } = useAuth();
  const isReviewer = role === 'reviewer';
  const { data, loading, error, reload } = useApi<AIModelsResponse>('/api/ai/models');

  const config = data?.config;
  const [textProvider, setTextProvider] = useState('nvidia');
  const [textModel, setTextModel] = useState('');
  const [fastModel, setFastModel] = useState('');
  const [imageProvider, setImageProvider] = useState('nvidia');
  const [imageModel, setImageModel] = useState('');
  const [reasoningEffort, setReasoningEffort] = useState('medium');
  const [enableThinking, setEnableThinking] = useState(false);
  const [fallbackGemini, setFallbackGemini] = useState(true);
  const [nvidiaKey, setNvidiaKey] = useState('');
  const [geminiKey, setGeminiKey] = useState('');
  const [syncEnv, setSyncEnv] = useState(true);
  const [notice, setNotice] = useState<{ type: 'success' | 'error'; text: string } | null>(null);
  const [testing, setTesting] = useState<string | null>(null);
  const [testResult, setTestResult] = useState<string | null>(null);

  useEffect(() => {
    if (config) {
      setTextProvider(config.text_provider || 'nvidia');
      setTextModel(config.text_model || '');
      setFastModel(config.fast_model || '');
      setImageProvider(config.image_provider || 'nvidia');
      setImageModel(config.image_model || '');
      setReasoningEffort(config.reasoning_effort || 'medium');
      setEnableThinking(!!config.enable_thinking);
      setFallbackGemini(config.fallback_to_gemini !== false);
    }
  }, [config]);

  const models = data?.models ?? [];
  const textModels = models.filter((m) => m.modality === 'text' && m.provider === textProvider);
  const imageModels = models.filter((m) => m.modality === 'image' && m.provider === imageProvider);

  const handleSave = async () => {
    try {
      const payload: Record<string, unknown> = {
        text_provider: textProvider,
        text_model: textModel,
        fast_model: fastModel,
        image_provider: imageProvider,
        image_model: imageModel,
        reasoning_effort: reasoningEffort,
        enable_thinking: enableThinking,
        fallback_to_gemini: fallbackGemini,
        sync_env: syncEnv,
      };
      if (nvidiaKey.trim()) payload.nvidia_api_key = nvidiaKey.trim();
      if (geminiKey.trim()) payload.gemini_api_key = geminiKey.trim();
      if (!nvidiaKey.trim() && config?.nvidia_key_configured) payload.clear_nvidia_key = true;
      if (!geminiKey.trim() && config?.gemini_key_configured) payload.clear_gemini_key = true;
      await api.post('/api/ai/config', payload);
      setNotice({ type: 'success', text: 'Configuração de IA e API Keys atualizada com sucesso!' });
      reload();
    } catch (err) {
      setNotice({ type: 'error', text: getApiErrorMessage(err, 'Não foi possível salvar a configuração de IA.') });
    }
  };

  const handleClearKey = async (provider: 'nvidia' | 'gemini') => {
    if (!window.confirm(`Remover a API Key da ${provider === 'nvidia' ? 'NVIDIA' : 'Gemini'} e desativar todos os modelos ${provider}?`)) return;
    try {
      await api.post('/api/ai/config', { sync_env: syncEnv, [provider === 'nvidia' ? 'clear_nvidia_key' : 'clear_gemini_key']: true });
      setNotice({ type: 'success', text: `Chave ${provider === 'nvidia' ? 'NVIDIA' : 'Gemini'} removida e modelos desativados!` });
      reload();
    } catch (err) {
      setNotice({ type: 'error', text: getApiErrorMessage(err, 'Não foi possível desativar a chave.') });
    }
  };

  const handleTest = async (kind: 'text' | 'image') => {
    const modelId = kind === 'text' ? textModel : imageModel;
    if (!modelId) return;
    setTesting(kind);
    setTestResult(null);
    try {
      const { data: res } = await api.post<{ ok: boolean; model?: string; latency_ms?: number; preview?: string; error?: string }>('/api/ai/test', {
        model_id: modelId,
        api_key: (kind === 'text' ? nvidiaKey : geminiKey).trim() || null,
      });
      if (res.ok) {
        setTestResult(`✅ ${res.model} respondeu em ${res.latency_ms}ms — ${res.preview}`);
      } else {
        setTestResult(`❌ Falha em ${modelId}: ${res.error || 'Erro desconhecido'}`);
      }
    } catch (err) {
      setTestResult(`❌ Erro de rede ao testar ${modelId}: ${getApiErrorMessage(err, '')}`);
    } finally {
      setTesting(null);
    }
  };

  return (
    <Card>
      <CardContent>
        <Typography variant="h6" component="h2" sx={{ mb: 2 }}>
          🤖 Modelos e API Keys (Hot-Reload)
        </Typography>

        {error && (
          <Alert severity="error" sx={{ mb: 2 }}>
            {error}
          </Alert>
        )}
        {loading && (
          <Box sx={{ display: 'flex', justifyContent: 'center', py: 4 }}>
            <CircularProgress />
          </Box>
        )}

        {!loading && !error && config && (
          <Stack spacing={2}>
            <Stack direction="row" spacing={2} sx={{ flexWrap: 'wrap' }}>
              <TextField select label="Provedor texto" value={textProvider} onChange={(e) => setTextProvider(e.target.value)} disabled={isReviewer} sx={{ minWidth: 160 }}>
                <option value="nvidia">NVIDIA (Build / NIM)</option>
                <option value="gemini">Google Gemini</option>
              </TextField>
              <TextField select label="Provedor imagem" value={imageProvider} onChange={(e) => setImageProvider(e.target.value)} disabled={isReviewer} sx={{ minWidth: 160 }}>
                <option value="nvidia">NVIDIA GenAI (FLUX.2 / FLUX 3)</option>
                <option value="gemini">Google Gemini Image</option>
              </TextField>
            </Stack>

            <Stack direction="row" spacing={2} sx={{ flexWrap: 'wrap' }}>
              <TextField select label="Modelo texto" value={textModel} onChange={(e) => setTextModel(e.target.value)} disabled={isReviewer} sx={{ minWidth: 220 }}>
                {textModels.map((m) => (
                  <option key={m.id} value={m.id}>
                    {m.label}
                    {!m.enabled ? ' [DESATIVADO]' : m.free_endpoint ? ' [FREE]' : ''}
                  </option>
                ))}
              </TextField>
              <TextField select label="Modelo rápido" value={fastModel} onChange={(e) => setFastModel(e.target.value)} disabled={isReviewer} sx={{ minWidth: 220 }}>
                {textModels.map((m) => (
                  <option key={m.id} value={m.id}>
                    {m.label}
                  </option>
                ))}
              </TextField>
              <TextField select label="Modelo imagem" value={imageModel} onChange={(e) => setImageModel(e.target.value)} disabled={isReviewer} sx={{ minWidth: 220 }}>
                {imageModels.map((m) => (
                  <option key={m.id} value={m.id}>
                    {m.label}
                    {!m.enabled ? ' [DESATIVADO]' : m.free_endpoint ? ' [FREE]' : ''}
                  </option>
                ))}
              </TextField>
            </Stack>

            <Stack direction="row" spacing={2} sx={{ flexWrap: 'wrap' }}>
              <TextField select label="Esforço de raciocínio" value={reasoningEffort} onChange={(e) => setReasoningEffort(e.target.value)} disabled={isReviewer}>
                <option value="low">low</option>
                <option value="medium">medium</option>
                <option value="high">high</option>
              </TextField>
            </Stack>

            <Stack direction="row" spacing={3} sx={{ flexWrap: 'wrap' }}>
              <Stack direction="row" alignItems="center" spacing={1}>
                <Switch checked={enableThinking} onChange={(e) => setEnableThinking(e.target.checked)} disabled={isReviewer} />
                <Typography variant="body2">Habilitar raciocínio (thinking)</Typography>
              </Stack>
              <Stack direction="row" alignItems="center" spacing={1}>
                <Switch checked={fallbackGemini} onChange={(e) => setFallbackGemini(e.target.checked)} disabled={isReviewer} />
                <Typography variant="body2">Fallback para Gemini</Typography>
              </Stack>
              <Stack direction="row" alignItems="center" spacing={1}>
                <Switch checked={syncEnv} onChange={(e) => setSyncEnv(e.target.checked)} disabled={isReviewer} />
                <Typography variant="body2">Grava em .env (sync_env)</Typography>
              </Stack>
            </Stack>

            <Stack spacing={1}>
              <TextField
                label="API Key NVIDIA (deixa em branco para limpar)"
                type="password"
                value={nvidiaKey}
                onChange={(e) => setNvidiaKey(e.target.value)}
                disabled={isReviewer}
                sx={{ maxWidth: 320 }}
              />
              <TextField
                label="API Key Gemini (deixa em branco para limpar)"
                type="password"
                value={geminiKey}
                onChange={(e) => setGeminiKey(e.target.value)}
                disabled={isReviewer}
                sx={{ maxWidth: 320 }}
              />
            </Stack>

            {config?.nvidia_key_configured !== undefined && (
              <Button size="small" onClick={() => handleClearKey('nvidia')} disabled={isReviewer || !config.nvidia_key_configured}>
                Limpar chave NVIDIA
              </Button>
            )}
            {config?.gemini_key_configured !== undefined && (
              <Button size="small" onClick={() => handleClearKey('gemini')} disabled={isReviewer || !config.gemini_key_configured}>
                Limpar chave Gemini
              </Button>
            )}

            <Button variant="contained" onClick={handleSave} disabled={isReviewer}>
              💾 Salvar e Aplicar Agora
            </Button>
            {testResult && <Typography variant="body2" color={testResult.startsWith('✅') ? 'success.main' : 'error.main'}>{testResult}</Typography>}
            <Stack direction="row" spacing={1}>
              <Button size="small" onClick={() => handleTest('text')} disabled={testing !== null || isReviewer || !textModel}>
                ⚡ Testar Modelo Texto
              </Button>
              <Button size="small" onClick={() => handleTest('image')} disabled={testing !== null || isReviewer || !imageModel}>
                🎨 Testar Modelo Imagem
              </Button>
            </Stack>
          </Stack>
        )}
        {notice && (
          <Alert severity={notice.type === 'success' ? 'success' : 'error'} sx={{ mt: 2 }}>
            {notice.text}
          </Alert>
        )}
      </CardContent>
    </Card>
  );
}

// ── Seção: Integração LinkedIn (Credenciais, Tokens & OAuth) ─────────────────

function LinkedInSection() {
  const { role } = useAuth();
  const isReviewer = role === 'reviewer';
  const { data, loading, error, reload } = useApi<LinkedInConfigResponse>('/api/linkedin/config');

  const config = data?.config;
  const [clientId, setClientId] = useState('');
  const [clientSecret, setClientSecret] = useState('');
  const [accessToken, setAccessToken] = useState('');
  const [refreshToken, setRefreshToken] = useState('');
  const [orgId, setOrgId] = useState('');
  const [personUrn, setPersonUrn] = useState('');
  const [apiVersion, setApiVersion] = useState('202604');
  const [notice, setNotice] = useState<{ type: 'success' | 'error'; text: string } | null>(null);
  const [connResult, setConnResult] = useState<string | null>(null);

  useEffect(() => {
    if (config) {
      setClientId(config.client_id || '');
      setOrgId(config.org_id || '');
      setPersonUrn(config.person_urn || '');
      setApiVersion(config.api_version || '202604');
    }
  }, [config]);

  const handleSave = async () => {
    try {
      const payload: Record<string, unknown> = { sync_env: true };
      if (clientId.trim()) payload.client_id = clientId.trim();
      if (clientSecret.trim()) payload.client_secret = clientSecret.trim();
      if (accessToken.trim()) payload.access_token = accessToken.trim();
      if (refreshToken.trim()) payload.refresh_token = refreshToken.trim();
      if (orgId.trim()) payload.org_id = orgId.trim();
      if (personUrn.trim()) payload.person_urn = personUrn.trim();
      if (apiVersion.trim()) payload.api_version = apiVersion.trim();
      await api.post('/api/linkedin/config', payload);
      setNotice({ type: 'success', text: 'Configurações do LinkedIn salvas!' });
      reload();
    } catch (err) {
      setNotice({ type: 'error', text: getApiErrorMessage(err, 'Não foi possível salvar as configurações do LinkedIn.') });
    }
  };

  const handleTest = async () => {
    setConnResult('⏳ Testando conexão com a API do LinkedIn...');
    try {
      const { data: res } = await api.post<{ ok: boolean; connected?: boolean; person_name?: string; org_name?: string; followers?: number; api_version?: string; error?: string }>('/api/linkedin/test');
      if (res.ok && res.connected) {
        setConnResult(`✅ Conectado! Org: ${res.org_name || 'VisionAI'} | Perfil: ${res.person_name || '—'} | Seguidores: ${res.followers ?? 0} | API v${res.api_version || '—'}`);
      } else {
        setConnResult(`❌ Falha na conexão: ${res.error || 'Token inválido ou expirado'}`);
      }
    } catch (err) {
      setConnResult(`❌ Erro de rede: ${getApiErrorMessage(err, '')}`);
    }
  };

  const handleRefresh = async () => {
    try {
      await api.post('/api/linkedin/refresh-token');
      setNotice({ type: 'success', text: 'Access Token do LinkedIn renovado com sucesso!' });
      reload();
    } catch (err) {
      setNotice({ type: 'error', text: getApiErrorMessage(err, 'Falha ao renovar token — verifique Client Secret/Refresh Token ou use OAuth.') });
    }
  };

  return (
    <Card>
      <CardContent>
        <Typography variant="h6" component="h2" sx={{ mb: 2 }}>
          🔗 Integração LinkedIn (Credenciais, Tokens &amp; OAuth 2.0)
        </Typography>
        {error && (
          <Alert severity="error" sx={{ mb: 2 }}>
            {error}
          </Alert>
        )}
        {loading && (
          <Box sx={{ display: 'flex', justifyContent: 'center', py: 4 }}>
            <CircularProgress />
          </Box>
        )}
        {!loading && !error && config && (
          <Stack spacing={2}>
            <TextField label="Client ID" value={clientId} onChange={(e) => setClientId(e.target.value)} disabled={isReviewer} fullWidth />
            <TextField label="Client Secret" type="password" value={clientSecret} onChange={(e) => setClientSecret(e.target.value)} disabled={isReviewer} fullWidth />
            <TextField label="Access Token" type="password" value={accessToken} onChange={(e) => setAccessToken(e.target.value)} disabled={isReviewer} fullWidth />
            <TextField label="Refresh Token" type="password" value={refreshToken} onChange={(e) => setRefreshToken(e.target.value)} disabled={isReviewer} fullWidth />
            <TextField label="Org ID" value={orgId} onChange={(e) => setOrgId(e.target.value)} disabled={isReviewer} fullWidth />
            <TextField label="Person URN" value={personUrn} onChange={(e) => setPersonUrn(e.target.value)} disabled={isReviewer} fullWidth />
            <TextField label="API Version" value={apiVersion} onChange={(e) => setApiVersion(e.target.value)} disabled={isReviewer} sx={{ maxWidth: 160 }} />
            <StatusLine configured={config.access_token_configured} masked={config.access_token_masked} />
            <StatusLine configured={config.refresh_token_configured} masked={config.refresh_token_masked} />
            <StatusLine configured={config.client_secret_configured} masked={config.client_secret_masked} />
            <Stack direction="row" spacing={1} flexWrap="wrap">
              <Button variant="contained" onClick={handleSave} disabled={isReviewer}>
                💾 Salvar Config LinkedIn
              </Button>
              <Button variant="outlined" onClick={handleTest} disabled={isReviewer}>
                ⚡ Testar Conexão
              </Button>
              <Button variant="outlined" onClick={handleRefresh} disabled={isReviewer}>
                🔄 Renovar Access Token
              </Button>
            </Stack>
            {connResult && <Typography variant="body2" color={connResult.startsWith('✅') ? 'success.main' : 'error.main'}>{connResult}</Typography>}
          </Stack>
        )}
        {notice && (
          <Alert severity={notice.type === 'success' ? 'success' : 'error'} sx={{ mt: 2 }}>
            {notice.text}
          </Alert>
        )}
      </CardContent>
    </Card>
  );
}

// ── Seção: Perfil Pessoal LinkedIn (Hugo Marques) ────────────────────────────

function PersonalLinkedInSection() {
  const { role } = useAuth();
  const isReviewer = role === 'reviewer';
  const { data, loading, error } = useApi<PersonalLinkedInConfigResponse>('/api/linkedin/personal/config');

  const config = data?.config;
  const [clientId, setClientId] = useState('');
  const [clientSecret, setClientSecret] = useState('');
  const [notice, setNotice] = useState<{ type: 'success' | 'error'; text: string } | null>(null);
  const [testResult, setTestResult] = useState<string | null>(null);

  useEffect(() => {
    if (config) setClientId(config.client_id || '');
  }, [config]);

  const handleSave = async () => {
    try {
      const payload: Record<string, unknown> = {};
      if (clientId.trim()) payload.client_id = clientId.trim();
      if (clientSecret.trim()) payload.client_secret = clientSecret.trim();
      await api.post('/api/linkedin/personal/config', payload);
      setNotice({ type: 'success', text: 'Credenciais do perfil pessoal salvas!' });
    } catch (err) {
      setNotice({ type: 'error', text: getApiErrorMessage(err, 'Erro ao salvar credenciais do perfil pessoal.') });
    }
  };

  const handleTest = async () => {
    setTestResult('⏳ Testando conexão do perfil pessoal...');
    try {
      const { data: res } = await api.post<{ ok: boolean; connected?: boolean; person_name?: string; email?: string; person_urn?: string; error?: string }>('/api/linkedin/personal/test');
      if (res.ok && res.connected) {
        setTestResult(`✅ Conectado como ${res.person_name || '—'} (${res.email || ''}) · ${res.person_urn || ''}`);
      } else {
        setTestResult(`❌ ${res.error || 'Falha na conexão'}`);
      }
    } catch (err) {
      setTestResult(`❌ Erro de rede: ${getApiErrorMessage(err, '')}`);
    }
  };

  return (
    <Card>
      <CardContent>
        <Typography variant="h6" component="h2" sx={{ mb: 2 }}>
          👤 Perfil Pessoal LinkedIn (Hugo Marques)
        </Typography>
        {error && (
          <Alert severity="error" sx={{ mb: 2 }}>
            {error}
          </Alert>
        )}
        {loading && (
          <Box sx={{ display: 'flex', justifyContent: 'center', py: 4 }}>
            <CircularProgress />
          </Box>
        )}
        {!loading && !error && config && (
          <Stack spacing={2}>
            <TextField label="Client ID" value={clientId} onChange={(e) => setClientId(e.target.value)} disabled={isReviewer} fullWidth />
            <TextField label="Client Secret" type="password" value={clientSecret} onChange={(e) => setClientSecret(e.target.value)} disabled={isReviewer} fullWidth />
            <StatusLine configured={config.access_token_configured} masked={config.access_token_masked} />
            {data?.oauth_authorize_url && (
              <Button variant="outlined" href={data.oauth_authorize_url} target="_blank" rel="noopener noreferrer">
                🔗 Conectar Perfil Pessoal (OAuth)
              </Button>
            )}
            <Stack direction="row" spacing={1}>
              <Button variant="contained" onClick={handleSave} disabled={isReviewer}>
                💾 Salvar Credenciais
              </Button>
              <Button variant="outlined" onClick={handleTest} disabled={isReviewer}>
                ⚡ Testar Conexão
              </Button>
            </Stack>
            {testResult && <Typography variant="body2" color={testResult.startsWith('✅') ? 'success.main' : 'error.main'}>{testResult}</Typography>}
          </Stack>
        )}
        {notice && (
          <Alert severity={notice.type === 'success' ? 'success' : 'error'} sx={{ mt: 2 }}>
            {notice.text}
          </Alert>
        )}
      </CardContent>
    </Card>
  );
}

// ── Seção: Telegram ──────────────────────────────────────────────────────────

function TelegramSection() {
  const { role } = useAuth();
  const isReviewer = role === 'reviewer';
  const { data, loading, error, reload } = useApi<TelegramConfigResponse>('/api/telegram/config');

  const config = data?.config;
  const [chatId, setChatId] = useState('');
  const [botToken, setBotToken] = useState('');
  const [enabled, setEnabled] = useState(true);
  const [autoNotifyAudits, setAutoNotifyAudits] = useState(true);
  const [autoNotifyDrafts, setAutoNotifyDrafts] = useState(true);
  const [notice, setNotice] = useState<{ type: 'success' | 'error'; text: string } | null>(null);
  const [testResult, setTestResult] = useState<string | null>(null);
  const [webhookUrl, setWebhookUrl] = useState<string | null>(null);

  useEffect(() => {
    if (config) {
      setChatId(config.chat_id || '');
      setEnabled(!!config.enabled);
      setAutoNotifyAudits(!!config.auto_notify_audits);
      setAutoNotifyDrafts(!!config.auto_notify_drafts);
    }
  }, [config]);

  const handleSave = async () => {
    try {
      await api.post('/api/telegram/config', {
        chat_id: chatId.trim(),
        enabled,
        auto_notify_audits: autoNotifyAudits,
        auto_notify_drafts: autoNotifyDrafts,
        ...(botToken.trim() ? { bot_token: botToken.trim() } : {}),
      });
      setNotice({ type: 'success', text: 'Configuração do Telegram salva com segurança!' });
      reload();
      setBotToken('');
    } catch (err) {
      setNotice({ type: 'error', text: getApiErrorMessage(err, 'Erro ao salvar configuração do Telegram.') });
    }
  };

  const handleTest = async () => {
    try {
      await api.post('/api/telegram/test');
      setTestResult('✅ Mensagem entregue no seu Telegram!');
    } catch (err) {
      setTestResult(`❌ Falha: ${getApiErrorMessage(err, 'verifique Bot Token e Chat ID')}`);
    }
  };

  const handleRegisterWebhook = async () => {
    try {
      const { data: res } = await api.post<{ ok: boolean; webhook_url?: string; error?: string }>('/api/telegram/register-webhook');
      if (res.ok) {
        setWebhookUrl(res.webhook_url ?? null);
        setTestResult(`✅ Webhook registrado: ${res.webhook_url ?? ''}`);
      } else {
        setTestResult(`❌ Erro ao registrar webhook: ${res.error || ''}`);
      }
    } catch (err) {
      setTestResult(`❌ Erro de rede: ${getApiErrorMessage(err, '')}`);
    }
  };

  return (
    <Card>
      <CardContent>
        <Typography variant="h6" component="h2" sx={{ mb: 2 }}>
          🤖 Governança &amp; Aprovação via Telegram
        </Typography>
        {error && (
          <Alert severity="error" sx={{ mb: 2 }}>
            {error}
          </Alert>
        )}
        {loading && (
          <Box sx={{ display: 'flex', justifyContent: 'center', py: 4 }}>
            <CircularProgress />
          </Box>
        )}
        {!loading && !error && config && (
          <Stack spacing={2}>
            <TextField label="Chat ID" value={chatId} onChange={(e) => setChatId(e.target.value)} disabled={isReviewer} fullWidth />
            <TextField label="Bot Token (deixa em branco para não alterar)" type="password" value={botToken} onChange={(e) => setBotToken(e.target.value)} disabled={isReviewer} fullWidth />
            <Stack direction="row" spacing={3} sx={{ flexWrap: 'wrap' }}>
              <Stack direction="row" alignItems="center" spacing={1}>
                <Switch checked={enabled} onChange={(e) => setEnabled(e.target.checked)} disabled={isReviewer} />
                <Typography variant="body2">Habilitado</Typography>
              </Stack>
              <Stack direction="row" alignItems="center" spacing={1}>
                <Switch checked={autoNotifyAudits} onChange={(e) => setAutoNotifyAudits(e.target.checked)} disabled={isReviewer} />
                <Typography variant="body2">Notificar auditorias</Typography>
              </Stack>
              <Stack direction="row" alignItems="center" spacing={1}>
                <Switch checked={autoNotifyDrafts} onChange={(e) => setAutoNotifyDrafts(e.target.checked)} disabled={isReviewer} />
                <Typography variant="body2">Notificar rascunhos</Typography>
              </Stack>
            </Stack>
            <Stack direction="row" spacing={1} flexWrap="wrap">
              <Button variant="contained" onClick={handleSave} disabled={isReviewer}>
                💾 Salvar Config Telegram
              </Button>
              <Button variant="outlined" onClick={handleTest} disabled={isReviewer}>
                📨 Testar Mensagem
              </Button>
              <Button variant="outlined" onClick={handleRegisterWebhook} disabled={isReviewer}>
                🔗 Registrar Webhook
              </Button>
            </Stack>
            {testResult && <Typography variant="body2" color={testResult.startsWith('✅') ? 'success.main' : 'error.main'}>{testResult}</Typography>}
            {webhookUrl && <Typography variant="caption" color="text.secondary" sx={{ wordBreak: 'break-all' }}>Webhook: {webhookUrl}</Typography>}
          </Stack>
        )}
        {notice && (
          <Alert severity={notice.type === 'success' ? 'success' : 'error'} sx={{ mt: 2 }}>
            {notice.text}
          </Alert>
        )}
      </CardContent>
    </Card>
  );
}

export default function AiSettings() {
  return (
    <Box>
      <Box sx={{ mb: 3.5 }}>
        <Typography variant="h5" component="h1">
          IA, Modelos &amp; API Keys
        </Typography>
        <Typography variant="body2" color="text.secondary" sx={{ mt: 0.5 }}>
          Configure provedores, modelos, chaves de API e integrações (LinkedIn, perfil pessoal, Telegram).
        </Typography>
      </Box>
      <AIModelsSection />
      <Box sx={{ height: 2.5 }} />
      <LinkedInSection />
      <Box sx={{ height: 2.5 }} />
      <PersonalLinkedInSection />
      <Box sx={{ height: 2.5 }} />
      <TelegramSection />
    </Box>
  );
}
