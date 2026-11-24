import { apiClient } from './apiClient';

export interface TrainingPlanItem {
  id: string;
  title: string;
  description?: string;
  sport?: string;
  goal?: string;
  durationWeeks: number;
  isActive: boolean;
  createdAt?: string;
}

export interface TrainingSessionItem {
  id: string;
  planId?: string;
  sessionDate: string;
  scheduledAt: string;
  focus: string;
  intensity: string;
  durationMinutes: number;
  status: string;
  completedAt?: string;
  athleteFeedback?: string;
}

export interface TrainingSummaryData {
  totalSessions: number;
  completedSessions: number;
  totalMinutes: number;
  compliancePercentage: number;
  recentSessions: Array<{
    id: string;
    date: string;
    duration: number;
    focus: string;
    status: string;
  }>;
}

export const trainingService = {
  async getPlans(): Promise<TrainingPlanItem[]> {
    return apiClient.get<TrainingPlanItem[]>('/training/plans');
  },

  async createPlan(payload: {
    title: string;
    description?: string;
    sport?: string;
    goal?: string;
    duration_weeks?: number;
  }): Promise<TrainingPlanItem> {
    return apiClient.post<TrainingPlanItem>('/training/plans', payload);
  },

  async getSessions(limit = 20): Promise<TrainingSessionItem[]> {
    return apiClient.get<TrainingSessionItem[]>(`/training/sessions?limit=${limit}`);
  },

  async scheduleSession(payload: {
    plan_id?: string;
    session_date?: string;
    focus: string;
    intensity?: string;
    duration_minutes?: number;
    notes?: string;
  }): Promise<TrainingSessionItem> {
    return apiClient.post<TrainingSessionItem>('/training/sessions', payload);
  },

  async completeSession(sessionId: string, payload: {
    rpe?: number;
    duration_minutes?: number;
    notes?: string;
  }): Promise<{ id: string; status: string; loadScore: number }> {
    return apiClient.post(`/training/sessions/${sessionId}/complete`, payload);
  },

  async getSummary(): Promise<TrainingSummaryData> {
    return apiClient.get<TrainingSummaryData>('/training/summary');
  },
};
