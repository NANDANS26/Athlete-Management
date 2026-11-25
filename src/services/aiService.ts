import { apiClient } from './apiClient';

export interface MLForecastData {
  predictionId?: string;
  predictionType?: string;
  predictedValue: string | number;
  confidenceScore?: number;
  confidenceInterval?: [number, number];
  unit?: string;
  explanation?: {
    predicted_value?: number;
    confidence_interval_90?: [number, number];
    top_drivers?: Array<{ feature: string; importance: number; value: any }>;
    human_readable_summary?: string;
    transparency_notice?: string;
  };
  createdAt?: string;
}

export interface AIInsightsData {
  injuryRisk: string;
  riskColor: string;
  readinessScore: number | null;
  sleepDurationHours: number | null;
  primaryAdvice: string;
  hasTelemetry?: boolean;
  modelType?: string;
  isTrainedModel?: boolean;
  modelName?: string;
  modelVersion?: string;
  mlForecast?: MLForecastData | null;
  disclaimer?: string;
  recommendations: Array<{
    id: string;
    category: string;
    text: string;
    isActioned?: boolean;
    actionableSteps?: string[];
  }>;
}

export interface MLModelInfo {
  id: number;
  name: string;
  task_type: string;
  description: string;
  active_version?: {
    id: string;
    version_tag: string;
    trained_at: string;
    evaluation_metrics?: any;
  } | null;
}

export interface PredictResponse {
  status: 'success' | 'insufficient_data';
  athlete_id: string;
  metric_code: string;
  is_prediction_available: boolean;
  predicted_value?: number | null;
  unit?: string;
  confidence_interval?: [number, number] | null;
  confidence_score?: number | null;
  nominal_coverage?: number | null;
  conformal_margin_s?: number | null;
  dataset_version?: string;
  message?: string;
  model_version?: string;
  model_name?: string;
  explanation?: any;
  required_action?: string;
}

export const aiService = {
  async getInsights(): Promise<AIInsightsData> {
    return apiClient.get<AIInsightsData>('/ai/insights');
  },

  async getAthleteInsights(athleteId: string): Promise<AIInsightsData> {
    return apiClient.get<AIInsightsData>(`/ai/insights/${athleteId}`);
  },

  async getModels(): Promise<{ models: MLModelInfo[] }> {
    return apiClient.get<{ models: MLModelInfo[] }>('/ai/models');
  },

  async predict(athleteId: string, metricCode: string = 'SPRINT_40YD', customInput?: any): Promise<PredictResponse> {
    return apiClient.post<PredictResponse>('/ai/predict', {
      athlete_id: athleteId,
      metric_code: metricCode,
      custom_input: customInput,
    });
  },

  async getReadiness(athleteId: string): Promise<any> {
    return apiClient.get<any>(`/ai/readiness/${athleteId}`);
  },

  async dismissRecommendation(recommendationId: string): Promise<void> {
    return apiClient.post(`/ai/insights/${recommendationId}/dismiss`);
  },
};
