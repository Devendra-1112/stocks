import { create } from 'zustand';
import api from '../services/api';

interface UserPreferences {
  theme: string;
  preferred_currency: string;
  preferred_market: string;
  timezone: string;
  notify_email: boolean;
  notify_push: boolean;
}

interface User {
  id: number;
  email: string;
  full_name: string | null;
  avatar_url: string | null;
  role: string;
  preferences: UserPreferences;
}

interface AuthState {
  user: User | null;
  token: string | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  error: string | null;
  
  login: (email: string, password: string) => Promise<boolean>;
  register: (email: string, password: string, fullName: string) => Promise<boolean>;
  logout: () => void;
  updatePreferences: (preferences: UserPreferences) => Promise<boolean>;
  loadUserFromStorage: () => void;
}

export const useAuth = create<AuthState>((set, get) => ({
  user: null,
  token: null,
  isAuthenticated: false,
  isLoading: false,
  error: null,

  login: async (email, password) => {
    set({ isLoading: true, error: null });
    try {
      const params = new URLSearchParams();
      params.append('username', email);
      params.append('password', password);
      
      const response = await api.post('/auth/login', params, {
        headers: { 'Content-Type': 'application/x-www-form-urlencoded' }
      });
      
      const { access_token, user } = response.data;
      
      localStorage.setItem('token', access_token);
      localStorage.setItem('user', JSON.stringify(user));
      
      set({
        token: access_token,
        user: user,
        isAuthenticated: true,
        isLoading: false
      });
      return true;
    } catch (err: any) {
      const errMsg = err.response?.data?.detail || 'Authentication failed';
      set({ error: errMsg, isLoading: false });
      return false;
    }
  },

  register: async (email, password, fullName) => {
    set({ isLoading: true, error: null });
    try {
      await api.post('/auth/register', {
        email,
        password,
        full_name: fullName
      });
      set({ isLoading: false });
      return true;
    } catch (err: any) {
      const errMsg = err.response?.data?.detail || 'Registration failed';
      set({ error: errMsg, isLoading: false });
      return false;
    }
  },

  logout: () => {
    localStorage.removeItem('token');
    localStorage.removeItem('user');
    set({
      token: null,
      user: null,
      isAuthenticated: false,
      error: null
    });
  },

  updatePreferences: async (preferences) => {
    const currentUser = get().user;
    if (!currentUser) return false;
    
    set({ isLoading: true });
    try {
      const response = await api.put('/auth/me', {
        preferences: preferences
      });
      
      const updatedUser = response.data;
      localStorage.setItem('user', JSON.stringify(updatedUser));
      
      set({ user: updatedUser, isLoading: false });
      return true;
    } catch (err: any) {
      set({ error: 'Failed to update preferences', isLoading: false });
      return false;
    }
  },

  loadUserFromStorage: () => {
    const token = localStorage.getItem('token');
    const userStr = localStorage.getItem('user');
    
    if (token && userStr) {
      try {
        set({
          token,
          user: JSON.parse(userStr),
          isAuthenticated: true
        });
      } catch (e) {
        localStorage.removeItem('token');
        localStorage.removeItem('user');
      }
    }
  }
}));
