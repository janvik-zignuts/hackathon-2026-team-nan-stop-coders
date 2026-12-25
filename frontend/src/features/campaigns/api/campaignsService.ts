import { api } from '@/lib/api/client';
import { toQuery } from '@/lib/api/toQuery';
import { urls } from '@/lib/api/urls';

import type {
  AddedPosition,
  ApprovalPart,
  Campaign,
  CampaignChanges,
  CampaignListItem,
  CampaignListQuery,
  CampaignNotice,
  CampaignProgress,
  MissingItem,
  Interviewer,
  Monitoring,
  Page,
  PositionRounds,
  ReviewerOption,
  RoundInput,
  Rules,
  SavedPosition,
  SkillInput,
} from '../types';

type RequestOptions = { signal?: AbortSignal };
/** `updated_at` of the setup, as the exact text that was received. */
type Version = { updated_at: string };

const forPosition = (jobId: string) => toQuery({ job_id: jobId });

// One function for each endpoint.
export const campaignsService = {
  list: (query: CampaignListQuery, options?: RequestOptions) =>
    api.get<Page<CampaignListItem>>(`${urls.CAMPAIGNS.LIST}${toQuery(query)}`, options),
  detail: (id: string, options?: RequestOptions) => api.get<Campaign>(urls.CAMPAIGNS.DETAIL(id), options),
  progress: (id: string, options?: RequestOptions) => api.get<CampaignProgress>(urls.CAMPAIGNS.PROGRESS(id), options),
  missing: (id: string, options?: RequestOptions) =>
    api.get<{ missing: MissingItem[] }>(urls.CAMPAIGNS.MISSING(id), options),
  notice: (id: string, jobId: string, options?: RequestOptions) =>
    api.get<CampaignNotice>(`${urls.CAMPAIGNS.NOTICE(id)}${forPosition(jobId)}`, options),
  reviewerOptions: (id: string, options?: RequestOptions) =>
    api.get<{ items: ReviewerOption[] }>(urls.CAMPAIGNS.REVIEWER_OPTIONS(id), options),
  qr: (id: string, options?: RequestOptions) => api.get<{ svg: string }>(urls.CAMPAIGNS.QR(id), options),

  create: () => api.post<Campaign>(urls.CAMPAIGNS.CREATE, {}),
  copy: (id: string) => api.post<Campaign>(urls.CAMPAIGNS.COPY(id)),
  update: (id: string, body: CampaignChanges & Version) => api.patch<Campaign>(urls.CAMPAIGNS.DETAIL(id), body),

  duplicatePosition: (id: string, jobId: string, body: Version) =>
    api.post<AddedPosition>(urls.CAMPAIGNS.DUPLICATE_JOB(id, jobId), body),

  // AI. Each starts a background job. `replace_edits`: the person agreed to lose their own changes.
  suggestSkills: (id: string, jobId: string, replace_edits: boolean) =>
    api.post(`${urls.CAMPAIGNS.SUGGESTIONS(id)}${toQuery({ job_id: jobId, replace_edits })}`),
  suggestRounds: (id: string, jobId: string, replace_edits: boolean) =>
    api.post(`${urls.CAMPAIGNS.SUGGEST_ROUNDS(id)}${toQuery({ job_id: jobId, replace_edits })}`),
  suggestContent: (stepId: string, replace_edits: boolean) =>
    api.post(`${urls.ROUNDS.SUGGESTIONS(stepId)}${toQuery({ replace_edits })}`),

  // Rounds
  rounds: (id: string, jobId: string, options?: RequestOptions) =>
    api.get<PositionRounds>(`${urls.CAMPAIGNS.ROUNDS(id)}${forPosition(jobId)}`, options),
  /** Replaces everything: a setting that is left out goes back to its default. */
  saveInterviewers: (stepId: string, body: { interviewers: Interviewer[]; resume_percent: number } & Version) =>
    api.put<PositionRounds>(urls.ROUNDS.INTERVIEW_SETUP(stepId), body),
  approveRound: (stepId: string, body: Version) => api.post<PositionRounds>(urls.ROUNDS.APPROVAL(stepId), body),
  reopenRound: (stepId: string) => api.delete<PositionRounds>(urls.ROUNDS.APPROVAL(stepId)),
  finalise: (id: string, jobId: string, body: Version) =>
    api.post<PositionRounds>(`${urls.CAMPAIGNS.FINALISATION(id)}${forPosition(jobId)}`, body),
  reopenPosition: (id: string, jobId: string) =>
    api.delete<PositionRounds>(`${urls.CAMPAIGNS.FINALISATION(id)}${forPosition(jobId)}`),

  saveSkills: (id: string, jobId: string, body: { skills: SkillInput[] } & Version) =>
    api.put<Campaign>(`${urls.CAMPAIGNS.SKILLS(id)}${forPosition(jobId)}`, body),
  saveRules: (id: string, body: Rules & Version) => api.put<Campaign>(urls.CAMPAIGNS.RULES(id), body),
  saveSteps: (id: string, jobId: string, body: { steps: RoundInput[] } & Version) =>
    api.put<Campaign>(`${urls.CAMPAIGNS.STEPS(id)}${forPosition(jobId)}`, body),
  approve: (id: string, part: ApprovalPart, jobId: string | null, body: Version) =>
    api.post<Campaign>(`${urls.CAMPAIGNS.APPROVAL(id, part)}${toQuery({ job_id: jobId })}`, body),
  setMonitoring: (id: string, monitoring: Monitoring) =>
    api.put<Campaign>(urls.CAMPAIGNS.MONITORING(id), { monitoring }),
  setReviewers: (id: string, userIds: string[]) =>
    api.put<Campaign>(urls.CAMPAIGNS.REVIEWERS(id), { user_ids: userIds }),
  publish: (id: string) => api.post<Campaign>(urls.CAMPAIGNS.PUBLISH(id)),
  setStatus: (id: string, status: 'published' | 'paused' | 'closed') =>
    api.post<Campaign>(urls.CAMPAIGNS.STATUS(id), { status }),

  /** Positions of the whole organisation, to add one that already exists. */
  savedPositions: (query: { search: string; page: number; page_size: number }, options?: RequestOptions) =>
    api.get<Page<SavedPosition>>(`${urls.JOBS.LIST}${toQuery(query)}`, options),
};
