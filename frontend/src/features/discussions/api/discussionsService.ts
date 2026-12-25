import { DEMO_DISCUSSION_SETUP, DEMO_SUGGESTED_TOPICS } from '@/constants/demo/discussions';
import { demoResponse } from '@/lib/demo/demoResponse';

import type { DiscussionInput } from '../schema';
import type { DiscussionLink, DiscussionSetup, DiscussionTopic } from '../types';

type RequestOptions = { signal?: AbortSignal };

// Demo data until the API is ready. Changes last until the page is reloaded.
let topics = DEMO_DISCUSSION_SETUP.topics;

export const discussionsService = {
  setup: (options?: RequestOptions): Promise<DiscussionSetup> =>
    demoResponse({ ...DEMO_DISCUSSION_SETUP, topics }, options),

  /** Answers with only the new topics. Empty when there is nothing more to suggest. */
  suggestTopics: (): Promise<DiscussionTopic[]> => {
    const suggested = DEMO_SUGGESTED_TOPICS.filter((topic) => !topics.includes(topic));
    topics = [...topics, ...suggested];
    return demoResponse(suggested, { delayMs: 1200 });
  },

  create: (input: DiscussionInput): Promise<DiscussionLink> =>
    demoResponse({ url: `https://verviq.example/discussions/${input.topicId}-${crypto.randomUUID().slice(0, 8)}` }),
};
