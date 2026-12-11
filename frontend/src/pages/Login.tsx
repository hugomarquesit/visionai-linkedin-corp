import { useState } from 'react';
import type { FormEvent } from 'react';
import {
  Alert,
  Box,
  Button,
  CircularProgress,
  IconButton,
  InputAdornment,
  Stack,
  TextField,
  Typography,
} from '@mui/material';
import Visibility from '@mui/icons-material/Visibility';
import VisibilityOff from '@mui/icons-material/VisibilityOff';
import { Navigate, useNavigate } from 'react-router-dom';
import { getApiErrorMessage } from '@/api/client';
import { BrandLockup } from '@/components/Brand';
import { useAuth } from '@/contexts/AuthContext';

const HIGHLIGHTS = [
  'Posts criados pela IA a partir do DNA da marca',
  'Aprovação humana antes de qualquer publicação',
  'Agendamento, analytics e governança no mesmo lugar',
];

export default function Login() {
  const { role, isLoading, login } = useAuth();
  const navigate = useNavigate();
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [submitted, setSubmitted] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!isLoading && role) return <Navigate to="/dashboard" replace />;

  const usernameError = submitted && !username.trim() ? 'Informe o usuário.' : '';
  const passwordError = submitted && !password ? 'Informe a senha.' : '';

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setSubmitted(true);
    if (!username.trim() || !password) return;

    setSubmitting(true);
    setError(null);
    try {
      await login(username.trim(), password);
      navigate('/dashboard', { replace: true });
    } catch (err) {
      setError(getApiErrorMessage(err, 'Não foi possível entrar. Verifique usuário e senha.'));
    } finally {
      setSubmitting(false);
    }
  };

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

  return (
    <Box
      sx={{
        minHeight: '100dvh',
        display: 'grid',
        gridTemplateColumns: { xs: '1fr', md: '1.05fr 1fr' },
      }}
    >
      <Box
        sx={{
          display: { xs: 'none', md: 'flex' },
          flexDirection: 'column',
          justifyContent: 'space-between',
          gap: 6,
          p: { md: 8, lg: 12 },
          borderRight: '1px solid',
          borderColor: 'divider',
          background:
            'radial-gradient(circle at 15% 10%, rgba(158, 255, 0, 0.10), transparent 45%), radial-gradient(circle at 90% 90%, rgba(0, 85, 255, 0.16), transparent 45%), #080C14',
        }}
      >
        <BrandLockup />
        <Box>
          <Typography variant="h3" component="p" sx={{ maxWidth: 460 }}>
            Presença corporativa no LinkedIn, com engenharia e IA.
          </Typography>
          <Stack spacing={2} sx={{ mt: 5 }}>
            {HIGHLIGHTS.map((item) => (
              <Stack key={item} direction="row" spacing={1.5} alignItems="center">
                <Box
                  component="span"
                  aria-hidden="true"
                  sx={{ width: 8, height: 8, borderRadius: '50%', bgcolor: 'primary.main', flexShrink: 0 }}
                />
                <Typography variant="body1" color="text.secondary">
                  {item}
                </Typography>
              </Stack>
            ))}
          </Stack>
        </Box>
        <Typography variant="body2" color="text.disabled">
          corp.visionai.com.br
        </Typography>
      </Box>

      <Box
        sx={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          p: { xs: 2, sm: 5 },
        }}
      >
        <Box component="form" onSubmit={handleSubmit} noValidate sx={{ width: '100%', maxWidth: 400 }}>
          <Box sx={{ display: { md: 'none' }, mb: 5 }}>
            <BrandLockup />
          </Box>
          <Typography variant="h4" component="h1">
            Entrar
          </Typography>
          <Typography variant="body1" color="text.secondary" sx={{ mt: 0.5, mb: 4 }}>
            Acesse o Gerenciador LinkedIn Corporativo.
          </Typography>

          {error && (
            <Alert severity="error" sx={{ mb: 3 }}>
              {error}
            </Alert>
          )}

          <TextField
            label="Usuário"
            name="username"
            autoComplete="username"
            fullWidth
            autoFocus
            value={username}
            onChange={(event) => setUsername(event.target.value)}
            error={Boolean(usernameError)}
            helperText={usernameError}
            disabled={submitting}
            sx={{ mb: 2.5 }}
          />
          <TextField
            label="Senha"
            name="password"
            type={showPassword ? 'text' : 'password'}
            autoComplete="current-password"
            fullWidth
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            error={Boolean(passwordError)}
            helperText={passwordError}
            disabled={submitting}
            slotProps={{
              input: {
                endAdornment: (
                  <InputAdornment position="end">
                    <IconButton
                      onClick={() => setShowPassword((visible) => !visible)}
                      edge="end"
                      aria-label={showPassword ? 'Ocultar senha' : 'Mostrar senha'}
                    >
                      {showPassword ? <VisibilityOff /> : <Visibility />}
                    </IconButton>
                  </InputAdornment>
                ),
              },
            }}
          />

          <Button
            type="submit"
            fullWidth
            size="large"
            variant="contained"
            disabled={submitting}
            sx={{ mt: 1.5, py: 1.25 }}
          >
            {submitting ? (
              <>
                <CircularProgress size={18} color="inherit" sx={{ mr: 1 }} />
                Entrando…
              </>
            ) : (
              'Entrar'
            )}
          </Button>
        </Box>
      </Box>
    </Box>
  );
}
