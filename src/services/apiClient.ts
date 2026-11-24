/**
 * Athlete Management Platform - Secure API Client
 * Type-safe HTTP abstraction for communication with the Python FastAPI backend.
 * Enforces In-Memory Access Token Storage, HttpOnly Cookie Sessions, CSRF Protection,
 * and concurrent request refresh locking (Zero LocalStorage Token Exposure).
 */

export interface ApiResponse<T = any> {
  success: boolean;
  data?: T;
  error?: {
    code: string;
    message: string;
    details?: any;
  };
  correlation_id?: string;
}

export interface UserProfileResponse {
  id: string;
  email: string;
  full_name: string;
  first_name?: string;
  last_name?: string;
  profile_image_url?: string;
  roles: string[];
  is_active: boolean;
  is_verified: boolean;
  created_at: string;
}

export interface AuthTokensResponse {
  access_token: string;
  refresh_token?: string;
  token_type: string;
  expires_in: number;
}

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api/v1';

class ApiClient {
  private baseUrl: string;
  // Secure: Access token held strictly in memory - NEVER in localStorage
  private inMemoryAccessToken: string | null = null;
  // Mutex promise to handle concurrent API requests during token refresh
  private refreshPromise: Promise<string | null> | null = null;

  constructor(baseUrl: string) {
    this.baseUrl = baseUrl.replace(/\/+$/, '');
    // Sanitize any legacy tokens lingering in localStorage from previous versions
    try {
      localStorage.removeItem('auth_access_token');
      localStorage.removeItem('auth_refresh_token');
    } catch {
      // Ignore if localStorage unavailable
    }
  }

  public setAccessToken(token: string | null): void {
    this.inMemoryAccessToken = token;
  }

  public getAccessToken(): string | null {
    return this.inMemoryAccessToken;
  }

  public hasAccessToken(): boolean {
    return !!this.inMemoryAccessToken;
  }

  public clearSession(): void {
    this.inMemoryAccessToken = null;
    this.refreshPromise = null;
  }

  private getCookie(name: string): string | null {
    if (typeof document === 'undefined') return null;
    const value = `; ${document.cookie}`;
    const parts = value.split(`; ${name}=`);
    if (parts.length === 2) {
      return parts.pop()?.split(';').shift() || null;
    }
    return null;
  }

  public async refreshAccessToken(): Promise<string | null> {
    if (this.refreshPromise) {
      return this.refreshPromise;
    }

    this.refreshPromise = (async () => {
      try {
        const csrfToken = this.getCookie('csrf_token');
        const headers: Record<string, string> = {
          'Content-Type': 'application/json',
        };
        if (csrfToken) {
          headers['X-CSRF-Token'] = csrfToken;
        }

        const res = await fetch(`${this.baseUrl}/auth/refresh`, {
          method: 'POST',
          credentials: 'include',
          headers,
          body: JSON.stringify({}),
        });

        if (!res.ok) {
          this.inMemoryAccessToken = null;
          return null;
        }

        const data: AuthTokensResponse = await res.json();
        this.inMemoryAccessToken = data.access_token;
        return data.access_token;
      } catch {
        this.inMemoryAccessToken = null;
        return null;
      } finally {
        this.refreshPromise = null;
      }
    })();

    return this.refreshPromise;
  }

  public async request<T>(endpoint: string, options: RequestInit = {}): Promise<T> {
    const url = `${this.baseUrl}${endpoint.startsWith('/') ? endpoint : `/${endpoint}`}`;
    const headers = new Headers(options.headers || {});

    if (!headers.has('Content-Type') && !(options.body instanceof FormData)) {
      headers.set('Content-Type', 'application/json');
    }

    // Attach in-memory access token if available
    if (this.inMemoryAccessToken && !headers.has('Authorization')) {
      headers.set('Authorization', `Bearer ${this.inMemoryAccessToken}`);
    }

    // Attach CSRF token if cookie is present
    const csrfToken = this.getCookie('csrf_token');
    if (csrfToken && !headers.has('X-CSRF-Token')) {
      headers.set('X-CSRF-Token', csrfToken);
    }

    let response = await fetch(url, {
      ...options,
      credentials: 'include', // Automatically send and receive HttpOnly cookies
      headers,
    });

    // Handle 401 Unauthorized with automatic refresh token rotation
    if (response.status === 401 && !endpoint.includes('/auth/login') && !endpoint.includes('/auth/refresh')) {
      const newToken = await this.refreshAccessToken();
      if (newToken) {
        // Retry original request with newly issued in-memory access token
        headers.set('Authorization', `Bearer ${newToken}`);
        response = await fetch(url, {
          ...options,
          credentials: 'include',
          headers,
        });
      }
    }

    const contentType = response.headers.get('content-type');
    let data: any = null;
    if (contentType && contentType.includes('application/json')) {
      data = await response.json();
    } else {
      data = await response.text();
    }

    if (!response.ok) {
      const errorMsg = data?.error?.message || response.statusText || 'API request failed';
      const error = new Error(errorMsg);
      (error as any).status = response.status;
      (error as any).data = data;
      throw error;
    }

    return data as T;
  }

  public get<T>(endpoint: string, options?: RequestInit): Promise<T> {
    return this.request<T>(endpoint, { ...options, method: 'GET' });
  }

  public post<T>(endpoint: string, body?: any, options?: RequestInit): Promise<T> {
    return this.request<T>(endpoint, {
      ...options,
      method: 'POST',
      body: body ? JSON.stringify(body) : undefined,
    });
  }

  public patch<T>(endpoint: string, body?: any, options?: RequestInit): Promise<T> {
    return this.request<T>(endpoint, {
      ...options,
      method: 'PATCH',
      body: body ? JSON.stringify(body) : undefined,
    });
  }

  public put<T>(endpoint: string, body?: any, options?: RequestInit): Promise<T> {
    return this.request<T>(endpoint, {
      ...options,
      method: 'PUT',
      body: body ? JSON.stringify(body) : undefined,
    });
  }

  public delete<T>(endpoint: string, options?: RequestInit): Promise<T> {
    return this.request<T>(endpoint, { ...options, method: 'DELETE' });
  }
}

export const apiClient = new ApiClient(API_BASE_URL);
