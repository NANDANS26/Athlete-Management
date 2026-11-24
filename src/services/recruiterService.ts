import { apiClient } from './apiClient';

export interface RecruiterProfileData {
  id: string;
  user_id: string;
  fullName: string;
  email: string;
  organization: string;
  designation?: string;
  organization_type?: string;
  recruiter_type?: string;
  sportSpecialization?: string;
  sport_specialization?: string;
  experience?: number;
  experience_years?: number;
  age_group?: string;
  region?: string;
  phone?: string;
  goals?: string;
  verification_status?: string;
  profileComplete?: boolean;
  profile_complete?: boolean;
}

export const recruiterService = {
  async getMyProfile(): Promise<RecruiterProfileData> {
    return apiClient.get<RecruiterProfileData>('/recruiters/me');
  },

  async updateMyProfile(data: Partial<RecruiterProfileData>): Promise<{ message: string }> {
    return apiClient.patch<{ message: string }>('/recruiters/me', data);
  },
};
