import type { AnalyticsFilters } from '@/lib/analyticsFilters';
import { api } from '@/lib/api/client';
import { toQuery } from '@/lib/api/toQuery';
import { urls } from '@/lib/api/urls';
import type { Paged } from '@/lib/pagination';

import type {
  AddResult,
  ApplicationDetail,
  ApplicationItem,
  ApprovalPart,
  BackgroundJob,
  BoardColumn,
  BulkInput,
  BulkResult,
  Campaign,
  CampaignExport,
  CampaignListItem,
  CampaignNotice,
  CampaignResults,
  CampaignStatus,
  CampaignTemplate,
  CampaignUpdate,
  Decision,
  DecisionInput,
  ImportRow,
  InterviewQuestionInput,
  MissingItem,
  Monitoring,
  Opening,
  PersonRow,
  Progress,
  Questions,
  ResumeUploadResult,
  ReviewerOption,
  RulesInput,
  SavedQuestion,
  SkillInput,
  StepInput,
  Template,
  TestQuestionInput,
  TestQuestionUpdate,
  UploadCheck,
} from '../types';

type Options = { signal?: AbortSignal };

export type CampaignListParams = { search?: string; status?: CampaignStatus; page: number; page_size: number };
export type ApplicationListParams = {
  search?: string;
  sort?: 'newest' | 'score';
  needs_action?: boolean;
  stage?: string;
  job_id?: string;
  source?: string;
  candidate_type?: string;
  page: number;
  page_size: number;
};

export type BoardParams = { search?: string; job_id?: string };
export type SavedQuestionParams = { search?: string; page: number; page_size: number };

/** Checking and adding 1,000 people takes longer than other requests. */
const UPLOAD_LIST_MS = 120_000;

const { CAMPAIGNS, APPLICATIONS } = urls;
const part = (id: string, name: string, jobId?: string) => `${CAMPAIGNS.PART(id, name)}${toQuery({ job_id: jobId })}`;

export const campaignsService = {
  list: (params: CampaignListParams, options?: Options) =>
    api.get<Paged<CampaignListItem>>(`${CAMPAIGNS.LIST}${toQuery(params)}`, options),
  templates: (options?: Options) => api.get<{ items: Template[] }>(CAMPAIGNS.TEMPLATES, options),
  detail: (id: string, options?: Options) => api.get<Campaign>(CAMPAIGNS.ONE(id), options),
  create: (template: CampaignTemplate) => api.post<Campaign>(CAMPAIGNS.LIST, { template }),
  update: (id: string, body: CampaignUpdate) => api.patch<Campaign>(CAMPAIGNS.ONE(id), body),
  copy: (id: string) => api.post<Campaign>(CAMPAIGNS.PART(id, 'copy')),
  setStatus: (id: string, status: CampaignStatus) => api.post<Campaign>(CAMPAIGNS.PART(id, 'status'), { status }),

  // Setup
  /** Without `replaceEdits` the API refuses, with a 409, to replace skills that a person changed. */
  suggest: (id: string, jobId: string, replaceEdits: boolean) =>
    api.post<{ job_id: string }>(
      `${CAMPAIGNS.PART(id, 'suggestions')}${toQuery({ job_id: jobId, replace_edits: replaceEdits })}`,
    ),
  /** One background job writes and approves everything the job still needs. */
  prepare: (id: string, jobId: string) =>
    api.post<unknown>(`${CAMPAIGNS.PART(id, 'suggestions')}${toQuery({ job_id: jobId, prepare_all: true })}`),
  /** The organisation's own jobs, to add one to a campaign. 100 is the most the API gives at once. */
  openings: (options?: Options) =>
    api.get<Paged<Opening>>(`${urls.JOBS.LIST}${toQuery({ page: 1, page_size: 100 })}`, options),
  backgroundJob: (id: string, options?: Options) => api.get<BackgroundJob>(CAMPAIGNS.BACKGROUND_JOB(id), options),
  saveSkills: (id: string, jobId: string, updatedAt: string, skills: SkillInput[]) =>
    api.put<Campaign>(part(id, 'skills', jobId), { updated_at: updatedAt, skills }),
  saveSteps: (id: string, jobId: string, updatedAt: string, steps: StepInput[]) =>
    api.put<Campaign>(part(id, 'steps', jobId), { updated_at: updatedAt, steps }),
  saveRules: (id: string, rules: RulesInput) => api.put<Campaign>(CAMPAIGNS.PART(id, 'rules'), rules),
  approve: (id: string, approval: ApprovalPart, updatedAt: string, jobId?: string) =>
    api.post<Campaign>(part(id, `approvals/${approval}`, jobId), { updated_at: updatedAt }),
  reopen: (id: string, approval: ApprovalPart, updatedAt: string, jobId?: string) =>
    api.delete<Campaign>(part(id, `approvals/${approval}`, jobId), { updated_at: updatedAt }),
  saveMonitoring: (id: string, monitoring: Monitoring) =>
    api.put<Campaign>(CAMPAIGNS.PART(id, 'monitoring'), { monitoring }),
  missing: (id: string, options?: Options) =>
    api.get<{ missing: MissingItem[] }>(CAMPAIGNS.PART(id, 'missing'), options),
  publish: (id: string) => api.post<Campaign>(CAMPAIGNS.PART(id, 'publish')),

  // Questions
  questions: (id: string, jobId: string, options?: Options) =>
    api.get<Questions>(part(id, 'questions', jobId), options),
  addTestQuestion: (id: string, question: TestQuestionInput) =>
    api.post<unknown>(CAMPAIGNS.PART(id, 'test-questions'), question),
  approveTestQuestion: (questionId: string) => api.post<unknown>(`${CAMPAIGNS.TEST_QUESTION(questionId)}/approve`),
  approveTestQuestions: (id: string, jobId: string, ids: string[]) =>
    api.post<unknown>(part(id, 'test-questions/approve-all', jobId), { ids }),
  deleteTestQuestion: (questionId: string) => api.delete<unknown>(CAMPAIGNS.TEST_QUESTION(questionId)),
  addInterviewQuestion: (id: string, question: InterviewQuestionInput) =>
    api.post<unknown>(CAMPAIGNS.PART(id, 'interview-questions'), question),
  deleteInterviewQuestion: (questionId: string) => api.delete<unknown>(CAMPAIGNS.INTERVIEW_QUESTION(questionId)),
  updateTestQuestion: (questionId: string, change: TestQuestionUpdate) =>
    api.patch<unknown>(CAMPAIGNS.TEST_QUESTION(questionId), change),
  updateInterviewQuestion: (questionId: string, change: Partial<InterviewQuestionInput>) =>
    api.patch<unknown>(CAMPAIGNS.INTERVIEW_QUESTION(questionId), change),
  /** Every test question of the job, in the new order. */
  orderTestQuestions: (id: string, jobId: string, ids: string[]) =>
    api.put<unknown>(part(id, 'test-questions/order', jobId), { ids }),
  savedQuestions: (params: SavedQuestionParams, options?: Options) =>
    api.get<Paged<SavedQuestion>>(`${CAMPAIGNS.SAVED_QUESTIONS}${toQuery(params)}`, options),
  addFromSaved: (id: string, jobId: string, ids: string[], skillId?: string) =>
    api.post<unknown>(part(id, 'test-questions/from-saved', jobId), { ids, ...(skillId && { skill_id: skillId }) }),
  saveQuestion: (questionId: string) => api.post<unknown>(CAMPAIGNS.SAVED_QUESTIONS, { question_id: questionId }),
  deleteSavedQuestion: (id: string) => api.delete<unknown>(CAMPAIGNS.SAVED_QUESTION(id)),

  // What people read, and who rates them
  notice: (id: string, jobId: string, options?: Options) => api.get<CampaignNotice>(part(id, 'notice', jobId), options),
  reviewerOptions: (id: string, options?: Options) =>
    api.get<{ items: ReviewerOption[] }>(CAMPAIGNS.PART(id, 'reviewer-options'), options),
  saveReviewers: (id: string, userIds: string[]) =>
    api.put<Campaign>(CAMPAIGNS.PART(id, 'reviewers'), { user_ids: userIds }),

  // A published campaign
  qr: (id: string, options?: Options) => api.get<{ svg: string }>(CAMPAIGNS.PART(id, 'qr'), options),
  progress: (id: string, options?: Options) => api.get<Progress>(CAMPAIGNS.PART(id, 'progress'), options),
  results: (id: string, filters: AnalyticsFilters, options?: Options) =>
    api.get<CampaignResults>(`${urls.ANALYTICS.CAMPAIGN(id)}${toQuery(filters)}`, options),
  applications: (id: string, params: ApplicationListParams, options?: Options) =>
    api.get<Paged<ApplicationItem>>(`${CAMPAIGNS.PART(id, 'applications')}${toQuery(params)}`, options),
  addPerson: (id: string, jobId: string, row: PersonRow) =>
    api.post<AddResult>(CAMPAIGNS.PART(id, 'uploads/confirm'), { job_id: jobId, rows: [row] }),
  checkUpload: (id: string, jobId: string, rows: ImportRow[]) =>
    api.post<UploadCheck>(CAMPAIGNS.PART(id, 'uploads'), { job_id: jobId, rows }, { timeoutMs: UPLOAD_LIST_MS }),
  confirmUpload: (id: string, jobId: string, rows: ImportRow[]) =>
    api.post<AddResult>(CAMPAIGNS.PART(id, 'uploads/confirm'), { job_id: jobId, rows }, { timeoutMs: UPLOAD_LIST_MS }),
  /** Each file is named after the person's email. */
  uploadResumes: (id: string, files: File[]) => {
    const form = new FormData();
    for (const file of files) form.append('files', file);
    return api.post<ResumeUploadResult>(CAMPAIGNS.PART(id, 'resumes'), form, { timeoutMs: UPLOAD_LIST_MS });
  },
  board: (id: string, params: BoardParams, options?: Options) =>
    api.get<{ columns: BoardColumn[] }>(`${CAMPAIGNS.PART(id, 'board')}${toQuery(params)}`, options),
  /** Everyone in the campaign: the server takes no filters here. */
  exportCandidates: (id: string) => api.get<CampaignExport>(CAMPAIGNS.PART(id, 'export')),
  decideMany: (id: string, input: BulkInput) =>
    api.post<BulkResult>(CAMPAIGNS.PART(id, 'applications/bulk'), input, { timeoutMs: UPLOAD_LIST_MS }),

  // One application
  application: (id: string, options?: Options) => api.get<ApplicationDetail>(APPLICATIONS.ONE(id), options),
  decisions: (id: string, options?: Options) =>
    api.get<{ items: Decision[] }>(APPLICATIONS.PART(id, 'decisions'), options),
  decide: (id: string, decision: DecisionInput) =>
    api.post<{ unchecked_warnings: number; message_queued: boolean }>(APPLICATIONS.PART(id, 'decisions'), decision),
  resumeLink: (id: string) => api.get<{ url: string }>(APPLICATIONS.PART(id, 'resume/link')),
  personalLink: (id: string) => api.post<{ url: string; expires_at: string }>(APPLICATIONS.PART(id, 'personal-link')),
};
