import { useQuery } from '@tanstack/react-query';

import { topicQueries } from '../topicsQueries';
import type { TopicListParams } from '../topicsService';

export const useTopics = (params: TopicListParams) => useQuery(topicQueries.list(params));
