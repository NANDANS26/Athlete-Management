/**
 * Athlete Management Platform - Sports Analytics & Data Intelligence Service
 */

import { apiClient } from './apiClient';

export interface PersonalBestItem {
  test_name: string;
  value: number;
  unit: string;
  achieved_at: string;
  source: string;
  verified: boolean;
  is_lower_better: boolean;
  progression_count: number;
}

export interface AnalyticsOverview {
  athlete_id: string;
  athlete_name: string;
  personal_bests: PersonalBestItem[];
  training_consistency_30d_pct: number;
  total_active_days_30d: number;
  total_distance_km_30d: number;
  acwr_workload: {
    status: string;
    acute_load_7d?: number;
    chronic_load_28d_weekly_avg?: number;
    acwr?: number;
    risk_band?: string;
    recommendation?: string;
    disclaimer: string;
  };
  data_quality_score: number;
  quality_state: string;
}

export interface BenchmarkItem {
  test_name: string;
  athlete_value: number;
  unit: string;
  cohort_size: number;
  status: 'calculated' | 'insufficient_sample_size';
  percentile_rank?: number;
  cohort_median?: number;
  cohort_p75?: number;
  cohort_p90?: number;
  is_lower_better?: boolean;
  message?: string;
  sport: string;
  provenance: string;
}

export interface InsightItem {
  category: string;
  severity: 'info' | 'positive' | 'warning' | 'critical';
  title: string;
  summary: string;
  calculation_version: string;
  provenance?: Record<string, unknown>;
  disclaimer: string;
}

export interface DataQualityReport {
  athlete_id: string;
  quality_state: string;
  overall_quality_score_pct: number;
  summary: {
    total_activities_ingested: number;
    valid_activities: number;
    total_rejected_records: number;
  };
  provider_health: Array<{
    provider: string;
    is_connected: boolean;
    last_synced_at?: string;
    status: string;
    days_since_sync?: number;
  }>;
  recent_rejections: Array<{
    id: string;
    provider: string;
    record_type: string;
    reason: string;
    rejected_at: string;
  }>;
}

export interface DataLineageReport {
  athlete_id: string;
  generated_at: string;
  pipeline_version: string;
  activity_lineage: Array<{
    source_provider: string;
    record_count: number;
    first_observation?: string;
    latest_observation?: string;
  }>;
  performance_lineage: Array<{
    provenance_type: string;
    record_count: number;
    first_test?: string;
    latest_test?: string;
  }>;
  provenance_statement: string;
}

export const analyticsService = {
  async getOverview(athleteId: string): Promise<AnalyticsOverview> {
    return apiClient.get<AnalyticsOverview>(`/analytics/athletes/${athleteId}/overview`);
  },

  async getPerformance(athleteId: string): Promise<{ athlete_id: string; personal_bests: PersonalBestItem[] }> {
    return apiClient.get(`/analytics/athletes/${athleteId}/performance`);
  },

  async getWorkload(athleteId: string, days = 30): Promise<{
    athlete_id: string;
    trends: {
      window_days: number;
      total_duration_minutes: number;
      total_distance_km: number;
      training_consistency_pct: number;
      timeline: Array<{ date: string; duration_minutes: number; load: number }>;
    };
    period_comparison: {
      period_days: number;
      deltas: { duration_change_pct?: number; activity_count_change: number };
    };
    acwr_status: Record<string, unknown>;
  }> {
    return apiClient.get(`/analytics/athletes/${athleteId}/workload?days=${days}`);
  },

  async getRecovery(athleteId: string): Promise<Record<string, unknown>> {
    return apiClient.get(`/analytics/athletes/${athleteId}/recovery`);
  },

  async getDataQuality(athleteId: string): Promise<DataQualityReport> {
    return apiClient.get<DataQualityReport>(`/analytics/athletes/${athleteId}/data-quality`);
  },

  async getBenchmarks(athleteId: string): Promise<{ athlete_id: string; benchmarks: BenchmarkItem[] }> {
    return apiClient.get(`/analytics/athletes/${athleteId}/benchmarks`);
  },

  async getInsights(athleteId: string): Promise<{ athlete_id: string; insights: InsightItem[] }> {
    return apiClient.get(`/analytics/athletes/${athleteId}/insights`);
  },

  async getLineage(athleteId: string): Promise<DataLineageReport> {
    return apiClient.get<DataLineageReport>(`/analytics/athletes/${athleteId}/lineage`);
  },
};
