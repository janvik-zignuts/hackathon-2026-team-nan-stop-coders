import { useQuery } from '@tanstack/react-query';

import { voiceInterviewQueries } from '../voiceInterviewQueries';

export const useDiscussionScore = (id: string, enabled = true) =>
  useQuery({ ...voiceInterviewQueries.discussionScore(id), enabled });
