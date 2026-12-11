export const FORMAT_OPTIONS = [
  { value: 'insight', label: 'Insight técnico / opinião executiva' },
  { value: 'case', label: 'Estudo de caso (gargalo → arquitetura → métrica)' },
  { value: 'strategic_framework', label: 'Framework / checklist prático' },
  { value: 'storytelling', label: 'Bastidores de engenharia / storytelling' },
  { value: 'pulse_article', label: 'Análise profunda / artigo técnico' },
] as const;

export const TONE_OPTIONS = [
  { value: 'engenharia_direta', label: 'Engenharia direta (sóbrio, técnico)' },
  { value: 'desmistificacao', label: 'Desmistificação sem hype' },
  { value: 'diagnostico_executivo', label: 'Diagnóstico executivo (ROI, prazo, risco)' },
  { value: 'educativo', label: 'Didático técnico' },
] as const;

export const MEDIA_OPTIONS = [
  { value: 'image', label: 'Foto IA (FLUX)' },
  { value: 'video', label: 'Vídeo motion IA (MP4)' },
] as const;

export const FORMAT_LABELS: Record<string, string> = Object.fromEntries(
  FORMAT_OPTIONS.map((option) => [option.value, option.label])
);

export const TONE_LABELS: Record<string, string> = Object.fromEntries(
  TONE_OPTIONS.map((option) => [option.value, option.label])
);
