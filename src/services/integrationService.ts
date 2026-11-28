/**
 * Athlete Management Platform - Wearable Integrations & Telemetry Service
 */

import { apiClient } from './apiClient';

export interface ProviderInfo {
  id: string;
  name: string;
  type: 'oauth2' | 'mobile_bridge';
  isConfigured: boolean;
  supportedCategories: string[];
  requiresMobileBridge: boolean;
}

export interface ConnectionInfo {
  id: string;
  provider: string;
  isConnected: boolean;
  lastSyncedAt?: string;
  tokenExpiresAt?: string;
  scopes?: string;
  batteryLevel?: number;
}

export interface SyncLogItem {
  id: string;
  syncType: string;
  status: string;
  recordsDiscovered: number;
  recordsInserted: number;
  recordsUpdated: number;
  recordsRejected: number;
  startedAt: string;
  completedAt?: string;
  errorMessage?: string;
  correlationId: string;
}

export interface ACWRData {
  athlete_id: string;
  as_of_date: string;
  status: 'calculated' | 'insufficient_data';
  message?: string;
  acute_load_7d?: number;
  chronic_load_28d_weekly_avg?: number;
  acwr?: number;
  risk_band?: string;
  recommendation?: string;
  recorded_activities_in_window?: number;
  active_days_count?: number;
  timeline?: Array<{ date: string; daily_load: number }>;
  disclaimer: string;
}

export const integrationService = {
  async getProviders(): Promise<ProviderInfo[]> {
    return apiClient.get<ProviderInfo[]>('/integrations/providers');
  },

  async getConnections(): Promise<ConnectionInfo[]> {
    return apiClient.get<ConnectionInfo[]>('/integrations/connections');
  },

  async connectProvider(provider: string, redirectUri?: string): Promise<{
    provider: string;
    authorization_url: string;
    state: string;
    expires_at: string;
  }> {
    const query = redirectUri ? `?redirect_uri=${encodeURIComponent(redirectUri)}` : '';
    return apiClient.post(`/integrations/${provider}/connect${query}`);
  },

  async disconnectProvider(provider: string): Promise<{ message: string }> {
    return apiClient.post(`/integrations/${provider}/disconnect`);
  },

  async syncProvider(provider: string): Promise<{
    sync_id: string;
    status: string;
    records_discovered: number;
    records_inserted: number;
    records_updated: number;
    records_rejected: number;
    error_message?: string;
  }> {
    return apiClient.post(`/integrations/${provider}/sync`);
  },

  async getSyncHistory(provider: string, limit = 10): Promise<SyncLogItem[]> {
    return apiClient.get<SyncLogItem[]>(`/integrations/${provider}/sync-history?limit=${limit}`);
  },

  async getWorkloadACWR(asOfDate?: string): Promise<ACWRData> {
    const query = asOfDate ? `?as_of_date=${asOfDate}` : '';
    return apiClient.get<ACWRData>(`/integrations/workload/acwr${query}`);
  },
};
