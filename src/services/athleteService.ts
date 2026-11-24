import { apiClient } from './apiClient';

export interface AthleteProfileData {
  id: string;
  user_id: string;
  name: string;
  fullName?: string;
  email: string;
  sport: string;
  position: string;
  gender?: string;
  height_cm?: number;
  weight_kg?: number;
  height?: number;
  weight?: number;
  bodyFat?: number;
  body_fat?: number;
  muscleMass?: number;
  muscle_mass?: number;
  restingHeartRate?: number;
  resting_heart_rate?: number;
  sleepHours?: number;
  sleep_hours?: number;
  country?: string;
  city?: string;
  profile_image_url?: string;
  image?: string;
  bio?: string;
  fitnessLevel?: string;
  experience?: number;
  experience_years?: number;
  pastInjuries?: string;
  past_injuries?: string;
  medicalConditions?: string;
  medical_conditions?: string;
  allergies?: string;
  trainingGoal?: string;
  training_goal?: string;
  trainingIntensity?: string;
  training_intensity?: string;
  dietType?: string;
  diet_type?: string;
  waterIntake?: number;
  water_intake_liters?: number;
  eatingHabits?: string;
  eating_habits?: string;
  takesSupplements?: boolean;
  takes_supplements?: boolean;
  supplementList?: string;
  supplement_list?: string;
  journeyStartDate?: string;
  preferredTrainingTime?: string;
  scheduleSet?: boolean;
  onboardingCompleted?: boolean;
  verification_status?: string;
}

export const athleteService = {
  async getMyProfile(): Promise<AthleteProfileData> {
    return apiClient.get<AthleteProfileData>('/athletes/me');
  },

  async updateMyProfile(data: Partial<AthleteProfileData>): Promise<{ message: string }> {
    return apiClient.patch<{ message: string }>('/athletes/me', data);
  },

  async getAthleteById(id: string): Promise<AthleteProfileData> {
    return apiClient.get<AthleteProfileData>(`/athletes/${id}`);
  },
};
