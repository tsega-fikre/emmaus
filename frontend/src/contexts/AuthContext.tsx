import React, { createContext, useContext, useState, useEffect } from 'react';
import { User } from '../types';
import { api } from '../api/client';

interface AuthContextType {
  user: User | null;
  token: string | null;
  login: (username: string, password: string) => Promise<void>;
  logout: () => void;
  hasRole: (...roles: string[]) => boolean;
  loading: boolean;
  error: string | null;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<User | null>(null);
  const [token, setToken] = useState<string | null>(localStorage.getItem('expert_platform_token'));
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    async function loadUser() {
      const storedToken = localStorage.getItem('expert_platform_token');
      if (storedToken) {
        try {
          const profile = await api.getMe();
          setUser(profile);
        } catch {
          localStorage.removeItem('expert_platform_token');
          setUser(null);
          setToken(null);
        }
      }
      setLoading(false);
    }

    loadUser();

    const handleAuthExpired = () => {
      setUser(null);
      setToken(null);
    };

    window.addEventListener('auth-expired', handleAuthExpired);
    return () => window.removeEventListener('auth-expired', handleAuthExpired);
  }, []);

  const login = async (username: string, password: string) => {
    setError(null);
    setLoading(true);
    try {
      const loginResp = await api.login(username, password);
      setToken(loginResp.access_token);
      const profile = await api.getMe();
      setUser(profile);
    } catch (err: any) {
      setError(err.message || 'የመግቢያ ስህተት ተከስቷል');
      throw err;
    } finally {
      setLoading(false);
    }
  };

  const logout = () => {
    api.logout();
    setUser(null);
    setToken(null);
  };

  const hasRole = (...roles: string[]): boolean => {
    if (!user) return false;
    const userRoleNames = user.roles.map(r => r.role_name);
    if (userRoleNames.includes('SUPER_ADMIN')) return true;
    if (roles.includes('DEPARTMENT_HEAD') && userRoleNames.includes('DEPUTY_HEAD')) return true;
    return roles.some(role => userRoleNames.includes(role));
  };

  return (
    <AuthContext.Provider value={{ user, token, login, logout, hasRole, loading, error }}>
      {children}
    </AuthContext.Provider>
  );
};

export const useAuth = () => {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
};

