import { useQuery } from '@tanstack/react-query';

import type { DiscussionTopicQuery } from '../../types';
import { campaignQueries } from '../campaignsQueries';

export const useDiscussionTopics = (query: DiscussionTopicQuery) => useQuery(campaignQueries.discussionTopics(query));
