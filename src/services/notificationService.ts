import { apiClient } from './apiClient';

export interface NotificationItem {
  id: string;
  title: string;
  message: string;
  category: string;
  isRead: boolean;
  actionUrl?: string;
  createdAt: string;
}

export interface CommunityPostItem {
  id: string;
  authorName: string;
  title?: string;
  content: string;
  sport?: string;
  mediaUrl?: string;
  likesCount: number;
  upvotes: number;
  commentsCount: number;
  createdAt: string;
}

export const notificationService = {
  async getNotifications(): Promise<NotificationItem[]> {
    return apiClient.get<NotificationItem[]>('/notifications');
  },

  async markAsRead(id: string): Promise<void> {
    return apiClient.patch(`/notifications/${id}/read`);
  },

  async markAllAsRead(): Promise<void> {
    return apiClient.post('/notifications/read-all');
  },

  async getPreferences(): Promise<any> {
    return apiClient.get('/notifications/preferences');
  },

  async updatePreferences(payload: any): Promise<any> {
    return apiClient.patch('/notifications/preferences', payload);
  },

  async getCommunityPosts(sport?: string): Promise<CommunityPostItem[]> {
    const query = sport ? `?sport=${encodeURIComponent(sport)}` : '';
    return apiClient.get<CommunityPostItem[]>(`/community/posts${query}`);
  },

  async createCommunityPost(payload: string | { content: string; title?: string; sport?: string; media_url?: string }): Promise<any> {
    const body = typeof payload === 'string' ? { content: payload } : payload;
    return apiClient.post('/community/posts', body);
  },

  async voteCommunityPost(postId: string, direction: 'up' | 'down' = 'up'): Promise<any> {
    return apiClient.post(`/community/posts/${postId}/vote?direction=${direction}`);
  },

  async upvoteCommunityPost(postId: string): Promise<any> {
    return this.voteCommunityPost(postId, 'up');
  },
};
