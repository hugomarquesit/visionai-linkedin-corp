const numberFormatter = new Intl.NumberFormat('pt-BR');

export function formatNumber(value: number | null | undefined): string {
  return numberFormatter.format(value ?? 0);
}

export function formatPercent(value: number | null | undefined): string {
  return `${numberFormatter.format(value ?? 0)}%`;
}

/** Aceita ISO string ou timestamp em milissegundos. */
export function formatDate(input: string | number | null | undefined): string {
  if (input === null || input === undefined || input === '') return '—';
  const date = new Date(input);
  if (Number.isNaN(date.getTime())) return '—';
  return date.toLocaleDateString('pt-BR', { day: '2-digit', month: 'short', year: 'numeric' });
}

export function formatMonth(input: number | null | undefined): string {
  if (!input) return 'Acumulado';
  const date = new Date(input);
  if (Number.isNaN(date.getTime())) return 'Acumulado';
  return date.toLocaleDateString('pt-BR', { month: 'short', year: '2-digit' });
}

export function toMediaSrc(base64?: string | null, mime?: string | null): string | undefined {
  if (!base64) return undefined;
  return base64.startsWith('data:') ? base64 : `data:${mime || 'image/jpeg'};base64,${base64}`;
}

export function isVideoMime(mime?: string | null): boolean {
  return Boolean(mime && mime.includes('video'));
}

/** Alguns erros do LinkedIn chegam como JSON; mostra só a mensagem. */
export function humanizeErrorText(text: string | null | undefined): string {
  const raw = (text ?? '').trim();
  if (!raw) return '';
  if (raw.startsWith('{')) {
    try {
      const parsed = JSON.parse(raw) as { message?: unknown; error_description?: unknown };
      const message = parsed.message ?? parsed.error_description;
      if (typeof message === 'string' && message.trim()) return message;
    } catch {
      // Não é JSON válido: mostra o texto como veio.
    }
  }
  return raw;
}
