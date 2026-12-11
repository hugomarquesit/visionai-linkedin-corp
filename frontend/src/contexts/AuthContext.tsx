import { createContext, useCallback, useContext, useEffect, useState } from 'react';
import type { ReactNode } from 'react';
import api, { UNAUTHORIZED_EVENT } from '@/api/client';
import type { AuthStatus, Role } from '@/types';

interface AuthContextValue {
  role: Role | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  login: (username: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [role, setRole] = useState<Role | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    let active = true;

    api
      .get<AuthStatus>('/api/auth/status')
      .then((res) => {
        if (active && res.data.authenticated) setRole(res.data.role ?? 'admin');
      })
      .catch(() => undefined)
      .finally(() => {
        if (active) setIsLoading(false);
      });

    const handleUnauthorized = () => setRole(null);
    window.addEventListener(UNAUTHORIZED_EVENT, handleUnauthorized);
    return () => {
      active = false;
      window.removeEventListener(UNAUTHORIZED_EVENT, handleUnauthorized);
    };
  }, []);

  const login = useCallback(async (username: string, password: string) => {
    const res = await api.post<{ ok: boolean; role?: Role }>('/api/auth/login', {
      username,
      password,
    });
    setRole(res.data.role === 'reviewer' ? 'reviewer' : 'admin');
  }, []);

  const logout = useCallback(async () => {
    await api.post('/api/auth/logout').catch(() => undefined);
    setRole(null);
  }, []);

  return (
    <AuthContext.Provider value={{ role, isAuthenticated: role !== null, isLoading, login, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);
  if (!context) throw new Error('useAuth deve ser usado dentro de AuthProvider');
  return context;
}
