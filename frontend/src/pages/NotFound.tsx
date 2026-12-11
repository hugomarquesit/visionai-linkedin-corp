import { Box, Typography, Button } from '@mui/material';
import { Link as RouterLink } from 'react-router-dom';
import { BrandLockup } from '@/components/Brand';

export default function NotFound() {
  return (
    <Box
      sx={{
        minHeight: '100dvh',
        display: 'flex',
        flexDirection: 'column',
        alignItems: 'center',
        justifyContent: 'center',
        gap: 2,
        px: 3,
        textAlign: 'center',
      }}
    >
      <BrandLockup />
      <Typography variant="h4" component="h1" sx={{ color: 'primary.main', mt: 2 }}>
        Página não encontrada
      </Typography>
      <Typography variant="body1" color="text.secondary" sx={{ maxWidth: 420 }}>
        Este endereço não existe na nova interface.
      </Typography>
      <Button variant="contained" component={RouterLink} to="/dashboard" sx={{ mt: 1 }}>
        Ir para o dashboard
      </Button>
    </Box>
  );
}
