import { api } from '@/lib/api/client';
import { urls } from '@/lib/api/urls';

import type {
  CreatedInvitation,
  EvaluationResult,
  EventReviewInput,
  InterviewEvent,
  Invitation,
  InvitationLinkResult,
  InvitationInput,
  InviteContext,
  ProctoringOptions,
  Recording,
  RecordingLink,
  Transcript,
  VoiceInterview,
} from '../types';

type Options = { signal?: AbortSignal };

const listJobSkills = async (jobId: string, options?: Options) =>
  (await api.get<{ skills: { name: string; need: string }[] }>(urls.JOBS.DETAIL(jobId), options)).skills;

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

  /** Whether the person is in a campaign, and otherwise the skills of their job. */
  getInviteContext: async (applicationId: string, options?: Options): Promise<InviteContext> => {
    const { job, campaign, skills } = await api.get<{
      job: InviteContext['job'];
      campaign: { id: string } | null;
      skills: { name: string }[];
    }>(urls.CANDIDATES.DETAIL(applicationId), options);
    const candidateSkills = skills.map(({ name }) => name);
    if (campaign || !job) return { isCampaign: !!campaign, job, skills: [], candidateSkills };
    const saved = await listJobSkills(job.id, options);
    return { isCampaign: false, job, skills: saved.map(({ name }) => name), candidateSkills };
  },

  /** The API replaces the whole list, so what is there now is read first and kept. */
  addJobSkills: async (jobId: string, names: readonly string[]) => {
    const saved = await listJobSkills(jobId);
    const known = new Set(saved.map(({ name }) => name.toLowerCase()));
    const added = names.filter((name) => !known.has(name.toLowerCase())).map((name) => ({ name, need: 'required' }));
    await api.patch(urls.JOBS.UPDATE(jobId), {
      skills: [...saved.map(({ name, need }) => ({ name, need })), ...added],
    });
  },

  list: async (applicationId: string, options?: Options) =>
    (await api.get<{ items: VoiceInterview[] }>(urls.VOICE_INTERVIEWS.LIST(applicationId), options)).items,

  /** Every call is written to the audit log. */
  getTranscript: (id: string, options?: Options) => api.get<Transcript>(urls.VOICE_INTERVIEWS.TRANSCRIPT(id), options),

  listEvents: async (id: string, options?: Options) =>
    (await api.get<{ items: InterviewEvent[] }>(urls.VOICE_INTERVIEWS.EVENTS(id), options)).items,

  reviewEvent: (id: string, { eventId, review, note }: EventReviewInput) =>
    api.put<InterviewEvent>(urls.VOICE_INTERVIEWS.REVIEW_EVENT(id, eventId), { review, note }),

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
