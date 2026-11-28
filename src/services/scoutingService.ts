import { apiClient } from './apiClient';

export interface AthleteScoutCard {
  id: string;
  userId: string;
  name: string;
  sport: string;
  position: string;
  country?: string;
  city?: string;
  heightCm?: number;
  weightKg?: number;
  height?: number;
  weight?: number;
  experienceYears?: number;
  profileImageUrl?: string;
  image?: string;
  verificationStatus?: string;
  trainingIntensity?: string;
  isFixture?: boolean;
}

export interface AthleteScoutDetail extends AthleteScoutCard {
  bio?: string;
  performanceRecords: Array<{
    id: string;
    testName: string;
    value: number;
    unit: string;
    recordedAt: string;
  }>;
  hasFullConsent: boolean;
  medicalConditions?: string;
  pastInjuries?: string;
  allergies?: string;
}

export interface ShortlistItem {
  id: string;
  name: string;
  description?: string;
  itemCount: number;
  createdAt: string;
}

export interface InquiryItem {
  id: string;
  athleteId: string;
  recruiterId: string;
  status: string;
  subject: string;
  message: string;
  createdAt: string;
}

export const scoutingService = {
  async searchAthletes(params: {
    q?: string;
    sport?: string;
    position?: string;
    country?: string;
    page?: number;
    limit?: number;
  }): Promise<{ athletes: AthleteScoutCard[]; total: number; page: number; pages: number }> {
    const sp = new URLSearchParams();
    if (params.q) sp.append('q', params.q);
    if (params.sport) sp.append('sport', params.sport);
    if (params.position) sp.append('position', params.position);
    if (params.country) sp.append('country', params.country);
    if (params.page) sp.append('page', params.page.toString());
    if (params.limit) sp.append('limit', params.limit.toString());

    return apiClient.get(`/scouting/athletes?${sp.toString()}`);
  },

  async getAthleteDetail(athleteId: string): Promise<AthleteScoutDetail> {
    return apiClient.get<AthleteScoutDetail>(`/scouting/athletes/${athleteId}`);
  },

  async getShortlists(): Promise<ShortlistItem[]> {
    return apiClient.get<ShortlistItem[]>('/scouting/shortlists');
  },

  async createShortlist(name: string, description?: string): Promise<ShortlistItem> {
    return apiClient.post<ShortlistItem>('/scouting/shortlists', { name, description });
  },

  async getShortlist(shortlistId: string): Promise<any> {
    return apiClient.get(`/scouting/shortlists/${shortlistId}`);
  },

  async addAthleteToShortlist(shortlistId: string, athleteId: string, notes?: string): Promise<any> {
    return apiClient.post(`/scouting/shortlists/${shortlistId}/athletes`, { athlete_id: athleteId, notes });
  },

  async removeAthleteFromShortlist(shortlistId: string, athleteId: string): Promise<void> {
    return apiClient.delete(`/scouting/shortlists/${shortlistId}/athletes/${athleteId}`);
  },

  async sendInquiry(athleteId: string, subject: string, message: string): Promise<any> {
    return apiClient.post('/recruitment/inquiries', { athlete_id: athleteId, subject, message });
  },

  async listInquiries(): Promise<InquiryItem[]> {
    return apiClient.get<InquiryItem[]>('/recruitment/inquiries');
  },

  async grantConsent(recruiterId: string, scope = 'full', expiresInDays = 30): Promise<any> {
    return apiClient.post('/consents', { recruiter_id: recruiterId, scope, expires_in_days: expiresInDays });
  },

  async listConsents(): Promise<any[]> {
    return apiClient.get<any[]>('/consents');
  },

  async revokeConsent(consentId: string): Promise<any> {
    return apiClient.post(`/consents/${consentId}/revoke`);
  },
};
