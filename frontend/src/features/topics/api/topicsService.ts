import { api } from '@/lib/api/client';
import { toQuery } from '@/lib/api/toQuery';
import { urls } from '@/lib/api/urls';
import type { Paginated } from '@/lib/platform/types';

import type { Topic, TopicBody, TopicLevel, WorkField } from '../types';

export type TopicListParams = {
  page: number;
  page_size: number;
  search: string;
  field: WorkField | null;
  level: TopicLevel | null;
};

// One function for each endpoint.
export const topicsService = {
  list: (params: TopicListParams, options?: { signal?: AbortSignal }) =>
    api.get<Paginated<Topic>>(`${urls.PLATFORM.TOPICS}${toQuery(params)}`, options),
  create: (body: TopicBody) => api.post<Topic>(urls.PLATFORM.TOPICS, body),
  update: (id: string, body: Partial<TopicBody>) => api.patch<Topic>(urls.PLATFORM.TOPIC(id), body),
  remove: (id: string) => api.delete<void>(urls.PLATFORM.TOPIC(id)),
};
