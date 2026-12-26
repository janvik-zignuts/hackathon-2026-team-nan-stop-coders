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
  DiscussionTopic,
  DiscussionTopicQuery,
  MissingItem,
  InterviewSetup,
  Monitoring,
  OpeningSetup,
  Page,
  PositionRounds,
  ProjectKits,
  ReviewerOption,
  RoundContent,
  RoundInput,
  Rules,
  SavedPosition,
  SavedPositionDetail,
  SavedPositionQuery,
  SkillInput,
  TaskFile,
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

  /** Only an opening that is ready. The campaign gets a copy of its setup, which stays read only. */
  addFromOpening: (id: string, body: { job_id: string } & Version) =>
    api.post<AddedPosition>(urls.CAMPAIGNS.ADD_FROM_OPENING(id), body),
  /** Replaces the copy with what the opening has now. Only in a draft. */
  syncPosition: (id: string, jobId: string, body: Version) =>
    api.post<Campaign>(urls.CAMPAIGNS.SYNC_JOB(id, jobId), body),

  // AI. Each starts a background job. `replace_edits`: the person agreed to lose their own changes.
  suggestSkills: (id: string, jobId: string, replace_edits: boolean) =>
    api.post(`${urls.CAMPAIGNS.SUGGESTIONS(id)}${toQuery({ job_id: jobId, replace_edits })}`),
  suggestRounds: (id: string, jobId: string, replace_edits: boolean) =>
    api.post(`${urls.CAMPAIGNS.SUGGEST_ROUNDS(id)}${toQuery({ job_id: jobId, replace_edits })}`),
  /** For every round without content. The others stay as they are. */
  suggestAllContent: (id: string, jobId: string) =>
    api.post(`${urls.CAMPAIGNS.SUGGEST_CONTENT(id)}${forPosition(jobId)}`),
  /** `number_of_problems`: only for a work task. AI then writes exactly so many coding problems. */
  suggestContent: (stepId: string, replace_edits: boolean, number_of_problems?: number) =>
    api.post(`${urls.ROUNDS.SUGGESTIONS(stepId)}${toQuery({ replace_edits, number_of_problems })}`),

  // Rounds
  rounds: (id: string, jobId: string, options?: RequestOptions) =>
    api.get<PositionRounds>(`${urls.CAMPAIGNS.ROUNDS(id)}${forPosition(jobId)}`, options),
  saveContent: (stepId: string, body: { content: RoundContent } & Version) =>
    api.put<PositionRounds>(urls.ROUNDS.CONTENT(stepId), body),
  discussionTopics: (query: DiscussionTopicQuery, options?: RequestOptions) =>
    api.get<Page<DiscussionTopic>>(`${urls.DISCUSSION_TOPICS.LIST}${toQuery(query)}`, options),
  projectKits: (options?: RequestOptions) => api.get<ProjectKits>(urls.ROUNDS.PROJECT_KITS, options),
  checkProject: (stepId: string) => api.post(urls.ROUNDS.CHECK_PROJECT(stepId)),
  uploadTaskFile: (file: File) => {
    const body = new FormData();
    body.set('kind', 'task_file');
    body.set('file', file);
    return api.post<TaskFile>(urls.FILES.UPLOAD, body);
  },
  /** Replaces everything: a setting that is left out goes back to its default. */
  saveInterviewers: (stepId: string, body: InterviewSetup & Version) =>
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

  /** Openings of the whole organisation, to choose one for a campaign. */
  savedPositions: (query: SavedPositionQuery, options?: RequestOptions) =>
    api.get<Page<SavedPosition>>(`${urls.JOBS.LIST}${toQuery(query)}`, options),
  savedPosition: (id: string, options?: RequestOptions) => api.get<SavedPositionDetail>(urls.JOBS.DETAIL(id), options),
  openingSetup: (id: string, options?: RequestOptions) => api.get<OpeningSetup>(urls.JOBS.SETUP(id), options),
  /** Makes the place for the skills, rounds and questions of an opening. Safe to repeat. */
  startOpeningSetup: (id: string) => api.post<Campaign>(urls.JOBS.SETUP(id)),
};
