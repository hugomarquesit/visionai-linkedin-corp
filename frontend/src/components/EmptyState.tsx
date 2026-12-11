import { Box, Typography } from '@mui/material';
import type { SxProps, Theme } from '@mui/material/styles';
import type { ReactNode } from 'react';

interface EmptyStateProps {
  icon?: ReactNode;
  title: string;
  description?: string;
  action?: ReactNode;
  sx?: SxProps<Theme>;
}

export default function EmptyState({ icon, title, description, action, sx }: EmptyStateProps) {
  return (
    <Box sx={{ textAlign: 'center', py: { xs: 5, md: 7 }, px: 3, ...sx }}>
      {icon && (
        <Box sx={{ color: 'text.disabled', display: 'flex', justifyContent: 'center', mb: 1.5 }}>
          {icon}
        </Box>
      )}
      <Typography variant="h6" component="h3" sx={{ color: 'text.primary' }}>
        {title}
      </Typography>
      {description && (
        <Typography
          variant="body2"
          color="text.secondary"
          sx={{ mt: 0.5, maxWidth: 440, mx: 'auto' }}
        >
          {description}
        </Typography>
      )}
      {action && <Box sx={{ mt: 3, display: 'flex', justifyContent: 'center' }}>{action}</Box>}
    </Box>
  );
}
