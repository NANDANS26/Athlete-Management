import { apiClient } from './apiClient';

export interface NutritionDailySummary {
  date: string;
  calories: { current: number; target: number };
  protein: { current: number; target: number };
  carbs: { current: number; target: number };
  fat: { current: number; target: number };
  water: { current: number; target: number };
  mealCount: number;
}

export interface MealItem {
  id: string;
  name: string;
  foodName?: string;
  mealType: string;
  mealDate: string;
  calories: number;
  proteinGrams: number;
  carbsGrams: number;
  fatGrams: number;
  notes?: string;
}

export const nutritionService = {
  async getDailySummary(dateStr?: string): Promise<NutritionDailySummary> {
    const query = dateStr ? `?date_str=${dateStr}` : '';
    return apiClient.get<NutritionDailySummary>(`/nutrition/daily-summary${query}`);
  },

  async getMeals(dateStr?: string): Promise<MealItem[]> {
    const query = dateStr ? `?date_str=${dateStr}` : '';
    return apiClient.get<MealItem[]>(`/nutrition/meals${query}`);
  },

  async logMeal(payload: {
    meal_type: string;
    food_name: string;
    calories?: number;
    protein_g?: number;
    carbs_g?: number;
    fats_g?: number;
    notes?: string;
  }): Promise<MealItem> {
    return apiClient.post<MealItem>('/nutrition/meals', payload);
  },

  async deleteMeal(id: string): Promise<void> {
    return apiClient.delete(`/nutrition/meals/${id}`);
  },

  async logHydration(volumeMl: number): Promise<{ id: string; volumeMl: number }> {
    return apiClient.post('/nutrition/hydration', { volume_ml: volumeMl });
  },
};
