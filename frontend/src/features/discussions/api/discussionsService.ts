import { notConnected } from '@/lib/api/notConnected';

import type { DiscussionInput } from '../schema';
import type { DiscussionLink, DiscussionSetup, DiscussionTopic } from '../types';

type RequestOptions = { signal?: AbortSignal };

type DiscussionsService = {
  setup: (options?: RequestOptions) => Promise<DiscussionSetup>;
  /** Answers with only the new topics. Empty when there is nothing more to suggest. */
  suggestTopics: () => Promise<DiscussionTopic[]>;
  create: (input: DiscussionInput) => Promise<DiscussionLink>;
};

// The backend has no endpoints for this yet.
export const discussionsService: DiscussionsService = {
  setup: notConnected,
  suggestTopics: notConnected,
  create: notConnected,
};
