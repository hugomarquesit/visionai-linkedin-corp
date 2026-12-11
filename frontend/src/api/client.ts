import axios, { AxiosError } from 'axios';
import type { ApiErrorPayload } from '@/types';

export const API_BASE = import.meta.env.VITE_API_BASE ?? '';

/** Disparado quando a sessão expira (401 numa chamada à API). */
export const UNAUTHORIZED_EVENT = 'visionai:unauthorized';

const api = axios.create({
  baseURL: API_BASE,
  withCredentials: true,
});

api.interceptors.response.use(
  (response) => response,
  (error: AxiosError<ApiErrorPayload>) => {
    const url = error.config?.url ?? '';
    if (error.response?.status === 401 && !url.includes('/api/auth/')) {
      window.dispatchEvent(new Event(UNAUTHORIZED_EVENT));
    }
    return Promise.reject(error);
  }
);

export function getApiErrorMessage(error: unknown, fallback: string): string {
  if (axios.isAxiosError<ApiErrorPayload>(error)) {
    if (!error.response) {
      return 'Não foi possível contactar o servidor. Verifique a sua conexão.';
    }
    const detail = error.response.data?.detail;
    if (typeof detail === 'string' && detail.trim()) return detail;
    if (Array.isArray(detail) && detail.length > 0) {
      const messages = detail.map((item) => item.msg).filter(Boolean);
      if (messages.length > 0) return messages.join(' ');
    }
    const message = error.response.data?.message;
    if (typeof message === 'string' && message.trim()) return message;
  }
  return fallback;
}

export default api;
