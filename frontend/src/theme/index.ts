import { createTheme, responsiveFontSizes } from '@mui/material/styles';

// Marca VisionAI: fundo quase preto, verde-limão #9EFF00 como cor de ação.
const theme = responsiveFontSizes(
  createTheme({
    palette: {
      mode: 'dark',
      primary: { main: '#9EFF00', dark: '#8BE000', contrastText: '#050505' },
      secondary: { main: '#5B8DEF' },
      success: { main: '#9EFF00' },
      warning: { main: '#FBBF24' },
      error: { main: '#F87171' },
      info: { main: '#60A5FA' },
      background: { default: '#050505', paper: '#0C1220' },
      text: { primary: '#F8FAFC', secondary: '#94A3B8', disabled: '#64748B' },
      divider: 'rgba(148, 163, 184, 0.16)',
    },
    typography: {
      fontFamily: "'Outfit', 'Inter', system-ui, -apple-system, sans-serif",
      h1: { fontWeight: 700 },
      h2: { fontWeight: 700 },
      h3: { fontWeight: 700 },
      h4: { fontWeight: 700 },
      h5: { fontWeight: 700 },
      h6: { fontWeight: 600 },
      button: { textTransform: 'none', fontWeight: 600 },
    },
    shape: { borderRadius: 12 },
    components: {
      MuiCard: {
        styleOverrides: {
          root: {
            backgroundImage: 'none',
            border: '1px solid',
            borderColor: 'divider',
            borderRadius: 16,
            boxShadow: 'none',
          },
        },
      },
      MuiPaper: {
        styleOverrides: {
          root: { backgroundImage: 'none' },
        },
      },
      MuiButton: {
        defaultProps: { disableElevation: true },
      },
      MuiOutlinedInput: {
        styleOverrides: {
          root: {
            backgroundColor: 'rgba(5, 5, 5, 0.45)',
            '&:hover .MuiOutlinedInput-notchedOutline': {
              borderColor: 'rgba(148, 163, 184, 0.45)',
            },
          },
        },
      },
    },
  })
);

export default theme;
