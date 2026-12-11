import { Box, Typography } from '@mui/material';

export function BrandMark({ size = 34 }: { size?: number }) {
  return (
    <Box
      component="span"
      aria-hidden="true"
      sx={{
        width: size,
        height: size,
        flexShrink: 0,
        borderRadius: size * 0.28,
        bgcolor: 'primary.main',
        color: '#050505',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        fontWeight: 800,
        fontSize: size * 0.56,
        lineHeight: 1,
      }}
    >
      V
    </Box>
  );
}

export function BrandLockup({ size = 34 }: { size?: number }) {
  return (
    <Box sx={{ display: 'flex', alignItems: 'center', gap: 1.25 }}>
      <BrandMark size={size} />
      <Typography
        component="span"
        sx={{ fontWeight: 800, letterSpacing: '-0.02em', fontSize: '1.15rem', color: 'text.primary' }}
      >
        VisionAI
      </Typography>
    </Box>
  );
}
