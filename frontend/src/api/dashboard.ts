import { apiClient } from './client';
import type { components } from './schema';

export type DashboardSummary = components['schemas']['DashboardSummaryResponse'];
export type BirthdayPage = components['schemas']['BirthdayPageResponse'];
export type AnniversaryPage = components['schemas']['AnniversaryPageResponse'];

export async function getDashboardSummary(signal?: AbortSignal): Promise<DashboardSummary> {
  const response = await apiClient.get<DashboardSummary>('/dashboard/summary', { signal });
  return response.data;
}

export async function getUpcomingBirthdays(offset = 0, limit = 25, signal?: AbortSignal): Promise<BirthdayPage> {
  const response = await apiClient.get<BirthdayPage>('/dashboard/birthdays', {
    params: { offset, limit }, signal
  });
  return response.data;
}

export async function getUpcomingAnniversaries(offset = 0, limit = 25, signal?: AbortSignal): Promise<AnniversaryPage> {
  const response = await apiClient.get<AnniversaryPage>('/dashboard/anniversaries', {
    params: { offset, limit }, signal
  });
  return response.data;
}
