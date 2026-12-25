import { keepPreviousData, queryOptions, type QueryClient } from '@tanstack/react-query';

import { PLATFORM_KEYS } from '@/lib/platform/queryKeys';

import { topicsService, type TopicListParams } from './topicsService';

export const topicQueries = {
  list: (params: TopicListParams) =>
    queryOptions({
      queryKey: [...PLATFORM_KEYS.topics, 'list', params],
      queryFn: ({ signal }) => topicsService.list(params, { signal }),
      placeholderData: keepPreviousData,
    }),
};

export const refreshTopics = (queryClient: QueryClient) =>
  Promise.all([
    queryClient.invalidateQueries({ queryKey: PLATFORM_KEYS.topics }),
    queryClient.invalidateQueries({ queryKey: PLATFORM_KEYS.audit }),
  ]);
