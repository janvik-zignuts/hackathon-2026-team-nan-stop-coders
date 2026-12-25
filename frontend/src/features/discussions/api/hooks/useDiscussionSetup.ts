import { useQuery } from '@tanstack/react-query';

import { discussionQueries } from '../discussionsQueries';

export const useDiscussionSetup = () => useQuery(discussionQueries.setup());
