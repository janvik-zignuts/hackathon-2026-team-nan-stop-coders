import { useMutation } from '@tanstack/react-query';

import { voiceInterviewsService } from '../voiceInterviewsService';

/** A mutation, so that the private link is never cached and never asked for by itself. */
export const useRecordingLink = (applicationId: string) =>
  useMutation({
    mutationFn: (recordingId: string) => voiceInterviewsService.createRecordingLink(applicationId, recordingId),
    gcTime: 0,
  });
