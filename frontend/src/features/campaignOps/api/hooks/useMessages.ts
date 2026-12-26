import { useQuery } from '@tanstack/react-query';

import { reviewQueries } from '../reviewQueries';
import type { MessageListParams } from '../reviewService';

export const useMessages = (params: MessageListParams) => useQuery(reviewQueries.messages(params));
