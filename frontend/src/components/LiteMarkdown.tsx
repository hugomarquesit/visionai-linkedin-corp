import { Box, Typography } from '@mui/material';

/** Renderiza Markdown simples (títulos, listas, negrito) como texto seguro. */
export default function LiteMarkdown({ text }: { text: string }) {
  const lines = (text || '').split(/\r?\n/);

  const clean = (line: string) =>
    line
      .replace(/^#{1,6}\s+/, '')
      .replace(/^[-*•]\s+/, '')
      .replace(/\*\*(.+?)\*\*/g, '$1')
      .replace(/__(.+?)__/g, '$1')
      .replace(/`(.+?)`/g, '$1')
      .trim();

  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 0.75 }}>
      {lines.map((raw, index) => {
        const line = raw.trim();
        const key = `${index}`;

        if (!line) return <Box key={key} component="span" sx={{ height: 6 }} />;

        if (/^#{1,6}\s/.test(line)) {
          return (
            <Typography key={key} component="div" sx={{ fontWeight: 700, color: 'text.primary', mt: 0.5 }}>
              {clean(line)}
            </Typography>
          );
        }

        if (/^[-*•]\s+/.test(line)) {
          return (
            <Box key={key} sx={{ display: 'flex', gap: 1 }}>
              <Box component="span" sx={{ color: 'primary.main' }} aria-hidden="true">
                •
              </Box>
              <Typography component="div" variant="body2" color="text.secondary">
                {clean(line)}
              </Typography>
            </Box>
          );
        }

        return (
          <Typography key={key} component="div" variant="body2" color="text.secondary">
            {clean(line)}
          </Typography>
        );
      })}
    </Box>
  );
}
