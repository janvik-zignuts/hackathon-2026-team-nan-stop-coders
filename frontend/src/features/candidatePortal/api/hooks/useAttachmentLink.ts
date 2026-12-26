import { useMutation } from '@tanstack/react-query';

import { workTaskService } from '../workTaskService';

/** A mutation, so that the private link is never cached: each click asks for a new one. */
export const useAttachmentLink = (attemptId: string) =>
  useMutation({
    mutationFn: (fileId: string) => workTaskService.attachmentLink(attemptId, fileId),
    gcTime: 0,
    meta: { isCandidate: true },
  });
