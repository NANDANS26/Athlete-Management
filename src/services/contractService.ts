import { apiClient } from './apiClient';

export interface ContractItem {
  id: string;
  title: string;
  contractType: string;
  type: string;
  status: string;
  salary: number;
  value: number;
  currency: string;
  durationMonths?: number;
  bonusesIncluded?: boolean;
  createdAt: string;
}

export const contractService = {
  async getContracts(): Promise<ContractItem[]> {
    return apiClient.get<ContractItem[]>('/contracts');
  },

  async getContract(id: string): Promise<any> {
    return apiClient.get(`/contracts/${id}`);
  },

  async createContract(payload: {
    athlete_id: string;
    title: string;
    contract_type?: string;
    salary?: number;
    currency?: string;
    duration_months?: number;
    terms_text?: string;
  }): Promise<ContractItem> {
    return apiClient.post<ContractItem>('/contracts', payload);
  },

  async updateContract(id: string, payload: { status?: string; salary?: number; terms_text?: string }): Promise<any> {
    return apiClient.patch(`/contracts/${id}`, payload);
  },
};
