import { apiClient } from './apiClient';

export interface PerformanceRecordItem {
  id: string;
  athlete_id: string;
  test_id?: number;
  test_name: string;
  metric_value: number;
  value: number;
  unit: string;
  test_date: string;
  recorded_at: string;
  source: string;
  verified: boolean;
  notes?: string;
}

export interface PerformanceSummary {
  athleteId: string;
  totalRecords: number;
  personalBests: Array<{
    testName: string;
    unit: string;
    bestValue: number;
    latestValue: number;
    latestDate: string;
    historyCount: number;
  }>;
  recentRecords: Array<{
    id: string;
    testName: string;
    value: number;
    unit: string;
    date: string;
    source: string;
    verified: boolean;
  }>;
}

export const performanceService = {
  async getRecords(athleteId?: string): Promise<PerformanceRecordItem[]> {
    const query = athleteId ? `?athlete_id=${athleteId}` : '';
    return apiClient.get<PerformanceRecordItem[]>(`/performance/records${query}`);
  },

  async createRecord(payload: {
    test_id?: number;
    test_name: string;
    metric_value: number;
    unit: string;
    test_date?: string;
    notes?: string;
  }): Promise<PerformanceRecordItem> {
    return apiClient.post<PerformanceRecordItem>('/performance/records', payload);
  },

  async getSummary(athleteId?: string): Promise<PerformanceSummary> {
    const query = athleteId ? `?athlete_id=${athleteId}` : '';
    return apiClient.get<PerformanceSummary>(`/performance/summary${query}`);
  },

  async getProgress(testName: string, athleteId?: string): Promise<{
    testName: string;
    unit: string;
    timeline: Array<{ date: string; value: number; unit: string; notes?: string }>;
  }> {
    const query = `?test_name=${encodeURIComponent(testName)}${athleteId ? `&athlete_id=${athleteId}` : ''}`;
    return apiClient.get(`/performance/progress${query}`);
  },

  async getPerformanceTests(): Promise<any[]> {
    return apiClient.get('/performance-tests');
  },
};
