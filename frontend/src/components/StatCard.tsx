import { Box, Card, CardContent, Typography } from '@mui/material';
import type { ReactNode } from 'react';

interface StatCardProps {
  label: string;
  value: string;
  hint?: string;
  icon?: ReactNode;
}

export default function StatCard({ label, value, hint, icon }: StatCardProps) {
  return (
    <Card sx={{ height: '100%' }}>
      <CardContent sx={{ display: 'flex', justifyContent: 'space-between', gap: 2 }}>
        <Box sx={{ minWidth: 0 }}>
          <Typography variant="body2" color="text.secondary">
            {label}
          </Typography>
          <Typography
            component="div"
            sx={{
              mt: 0.5,
              fontSize: '1.9rem',
              fontWeight: 700,
              lineHeight: 1.2,
              fontVariantNumeric: 'tabular-nums',
              color: 'text.primary',
            }}
          >
            {value}
          </Typography>
          {hint && (
            <Typography variant="caption" color="text.disabled" sx={{ display: 'block', mt: 0.5 }}>
              {hint}
            </Typography>
          )}
        </Box>
        {icon && (
          <Box sx={{ color: 'primary.main', display: 'flex', alignItems: 'flex-start', pt: 0.5 }}>
            {icon}
          </Box>
        )}
      </CardContent>
    </Card>
  );
}
