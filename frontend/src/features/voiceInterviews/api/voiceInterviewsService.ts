import { api } from '@/lib/api/client';
import { urls } from '@/lib/api/urls';

import type {
  CreatedInvitation,
  EvaluationResult,
  EventReviewInput,
  HiringState,
  Integrity,
  IntegrityItem,
  IntegrityReviewInput,
  IntegrityTimeline,
  InterviewEvent,
  Invitation,
  InvitationLinkResult,
  InvitationInput,
  ProctoringOptions,
  Recording,
  RecordingLink,
  Transcript,
  VoiceInterview,
} from '../types';

type Options = { signal?: AbortSignal };

export const voiceInterviewsService = {
  /** Null when nobody invited this person yet. It never holds the link or the code. */
  getInvitation: async (applicationId: string, options?: Options) => {
    const { invitation } = await api.get<{ invitation: Invitation | null }>(
      urls.VOICE_INTERVIEWS.INVITATION(applicationId),
      options,
    );
    return invitation;
  },

  /** Needs `candidates.update`, also to read. */
  getInvitationLink: (applicationId: string, options?: Options) =>
    api.get<InvitationLinkResult>(urls.VOICE_INTERVIEWS.INVITATION_LINK(applicationId), options),

  getProctoringOptions: (options?: Options) =>
    api.get<ProctoringOptions>(urls.VOICE_INTERVIEWS.PROCTORING_OPTIONS, options),

  /** An earlier invitation stops working. No email is sent. */
  invite: (applicationId: string, input: InvitationInput) =>
    api.post<CreatedInvitation>(urls.VOICE_INTERVIEWS.INVITATION(applicationId), input),

  revokeInvitation: (applicationId: string) =>
    api.post<Record<string, never>>(urls.VOICE_INTERVIEWS.REVOKE_INVITATION(applicationId)),

  /** How far the person is on the way to an interview. */
  getHiringState: async (applicationId: string, options?: Options): Promise<HiringState> => {
    const { job, campaign, setup_campaign_id, stage, is_closed } = await api.get<{
      job: { id: string } | null;
      campaign: { id: string } | null;
      setup_campaign_id: string | null;
      stage: string;
      is_closed: boolean;
    }>(urls.CANDIDATES.DETAIL(applicationId), options);
    return {
      jobId: job?.id ?? null,
      campaignId: campaign?.id ?? setup_campaign_id,
      isInInterview: stage === 'interview',
      isClosed: is_closed,
    };
  },

  list: async (applicationId: string, options?: Options) =>
    (await api.get<{ items: VoiceInterview[] }>(urls.VOICE_INTERVIEWS.LIST(applicationId), options)).items,

  /** Every call is written to the audit log. */
  getTranscript: (id: string, options?: Options) => api.get<Transcript>(urls.VOICE_INTERVIEWS.TRANSCRIPT(id), options),

  listEvents: async (id: string, options?: Options) =>
    (await api.get<{ items: InterviewEvent[] }>(urls.VOICE_INTERVIEWS.EVENTS(id), options)).items,

  reviewEvent: (id: string, { eventId, review, note }: EventReviewInput) =>
    api.put<InterviewEvent>(urls.VOICE_INTERVIEWS.REVIEW_EVENT(id, eventId), { review, note }),

  getIntegrity: (id: string, options?: Options) => api.get<Integrity>(urls.VOICE_INTERVIEWS.INTEGRITY(id), options),

  /** Every call is written to the audit log. */
  getIntegrityTimeline: (id: string, options?: Options) =>
    api.get<IntegrityTimeline>(urls.VOICE_INTERVIEWS.INTEGRITY_TIMELINE(id), options),

  reviewIntegrity: (id: string, { eventId, status, note }: IntegrityReviewInput) =>
    api.put<IntegrityItem>(urls.VOICE_INTERVIEWS.REVIEW_INTEGRITY(id, eventId), { status, note }),

  getEvaluation: (id: string, options?: Options) =>
    api.get<EvaluationResult>(urls.VOICE_INTERVIEWS.EVALUATION(id), options),

  /** For an assessment that failed, or an interview that broke off. */
  evaluateAgain: (id: string) => api.post<EvaluationResult>(urls.VOICE_INTERVIEWS.EVALUATION(id)),

  listRecordings: async (applicationId: string, options?: Options) =>
    (await api.get<{ items: Recording[] }>(urls.VOICE_INTERVIEWS.RECORDINGS(applicationId), options)).items,

  /** Every call is written to the audit log, so ask only when someone presses Play. */
  createRecordingLink: (applicationId: string, recordingId: string) =>
    api.post<RecordingLink>(urls.VOICE_INTERVIEWS.RECORDING_LINK(applicationId, recordingId)),
};
