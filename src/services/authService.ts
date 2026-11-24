import { apiClient, AuthTokensResponse, UserProfileResponse } from './apiClient';

export interface RegisterPayload {
  email: string;
  password: string;
  full_name: string;
  role: 'athlete' | 'recruiter' | 'coach' | 'admin';
}

export interface LoginPayload {
  email: string;
  password: string;
}

export const authService = {
  async register(payload: RegisterPayload): Promise<UserProfileResponse> {
    const user = await apiClient.post<UserProfileResponse>('/auth/register', payload);
    localStorage.setItem('cached_user_profile', JSON.stringify(user));
    return user;
  },

  async login(payload: LoginPayload): Promise<AuthTokensResponse> {
    const data = await apiClient.post<AuthTokensResponse>('/auth/login', payload);
    if (data?.access_token) {
      apiClient.setTokens(data.access_token, data.refresh_token);
      try {
        const user = await this.getCurrentUser();
        localStorage.setItem('cached_user_profile', JSON.stringify(user));
      } catch {
        // quiet fallback
      }
    }
    return data;
  },

  async getCurrentUser(): Promise<UserProfileResponse> {
    const user = await apiClient.get<UserProfileResponse>('/users/me');
    localStorage.setItem('cached_user_profile', JSON.stringify(user));
    return user;
  },

  getCachedUser(): UserProfileResponse | null {
    try {
      const stored = localStorage.getItem('cached_user_profile');
      return stored ? JSON.parse(stored) : null;
    } catch {
      return null;
    }
  },

  async logout(): Promise<void> {
    try {
      const refreshToken = localStorage.getItem('auth_refresh_token');
      if (refreshToken) {
        await apiClient.post('/auth/logout', { refresh_token: refreshToken });
      }
    } catch (e) {
      console.warn('Logout API call failed:', e);
    } finally {
      localStorage.removeItem('cached_user_profile');
      apiClient.clearTokens();
    }
  },

  isAuthenticated(): boolean {
    return !!localStorage.getItem('auth_access_token');
  },
};
