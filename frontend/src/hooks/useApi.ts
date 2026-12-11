import { useCallback, useEffect, useState } from 'react';
import api, { getApiErrorMessage } from '@/api/client';

interface UseApiOptions {
  /** Quando false, não faz a chamada. Trocar para true dispara uma nova carga. */
  enabled?: boolean;
}

interface UseApiResult<T> {
  data: T | null;
  loading: boolean;
  error: string | null;
  reload: () => void;
}

/** Chamada GET com estados de carregamento e erro padronizados. */
export function useApi<T>(path: string, options: UseApiOptions = {}): UseApiResult<T> {
  const { enabled = true } = options;
  const [data, setData] = useState<T | null>(null);
  const [loading, setLoading] = useState(enabled);
  const [error, setError] = useState<string | null>(null);
  const [reloadNonce, setReloadNonce] = useState(0);

  useEffect(() => {
    if (!enabled) return undefined;
    let active = true;

    setLoading(true);
    api
      .get<T>(path)
      .then((res) => {
        if (!active) return;
        setData(res.data);
        setError(null);
      })
      .catch((err: unknown) => {
        if (!active) return;
        setError(getApiErrorMessage(err, 'Não foi possível carregar os dados.'));
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [path, enabled, reloadNonce]);

  const reload = useCallback(() => setReloadNonce((nonce) => nonce + 1), []);

  return { data, loading, error, reload };
}
