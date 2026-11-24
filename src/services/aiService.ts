import { apiClient } from './apiClient';

export interface AIInsightsData {
  injuryRisk: string;
  riskColor: string;
  readinessScore: number;
  sleepDurationHours: number;
  primaryAdvice: string;
  recommendations: Array<{
    id: string;
    category: string;
    text: string;
    actionableSteps?: string[];
  }>;
}

export const aiService = {
  async getInsights(): Promise<AIInsightsData> {
    return apiClient.get<AIInsightsData>('/ai/insights');
  },

  async dismissRecommendation(recommendationId: string): Promise<void> {
    return apiClient.post(`/ai/insights/${recommendationId}/dismiss`);
  },
};
