import { apiClient } from './apiClient';

export interface LatestHealthMetrics {
  recoveryScore?: number;
  restingHeartRate?: number;
  restingHr?: number;
  sleepScore?: number;
  sleepDurationHours?: number;
  fatigueScore?: number;
  activeInjuriesCount?: number;
  lastUpdated?: string;
}

export interface WearableDeviceItem {
  id: number;
  name: string;
  deviceType: string;
  description?: string;
}

export interface WearableConnectionItem {
  id: string;
  deviceType: string;
  provider: string;
  isConnected: boolean;
  isActive: boolean;
  lastSyncedAt?: string;
  batteryLevel?: number;
}

export const healthService = {
  async getLatestMetrics(): Promise<LatestHealthMetrics> {
    return apiClient.get<LatestHealthMetrics>('/health-metrics/latest');
  },

  async getMetricHistory(metricCode = 'recovery', days = 14): Promise<{
    metricCode: string;
    history: Array<{ date: string; value: number }>;
  }> {
    return apiClient.get(`/health-metrics/history?metric_code=${metricCode}&days=${days}`);
  },

  async recordRecovery(payload: {
    recovery_score: number;
    resting_hr?: number;
    sleep_quality_pct?: number;
    fatigue_level?: number;
    notes?: string;
  }): Promise<{ id: string; recoveryScore: number }> {
    return apiClient.post('/health/recovery', payload);
  },

  async getWearableDevices(): Promise<WearableDeviceItem[]> {
    return apiClient.get<WearableDeviceItem[]>('/wearables/devices');
  },

  async getConnections(): Promise<WearableConnectionItem[]> {
    return apiClient.get<WearableConnectionItem[]>('/wearables/connections');
  },

  async connectDevice(deviceType: string): Promise<WearableConnectionItem> {
    return apiClient.post<WearableConnectionItem>('/wearables/connections', { device_type: deviceType });
  },

  async syncConnection(connectionId: string): Promise<{ message: string; lastSyncedAt: string }> {
    return apiClient.post(`/wearables/connections/${connectionId}/sync`);
  },
};
