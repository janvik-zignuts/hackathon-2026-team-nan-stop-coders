import { api } from '@/lib/api/client';
import { urls } from '@/lib/api/urls';

import type {
  AddResult,
  ApplicationDetail,
  ApplicationItem,
  ApprovalPart,
  BackgroundJob,
  Campaign,
  CampaignListItem,
  CampaignStatus,
  CampaignTemplate,
  CampaignUpdate,
  Decision,
  DecisionInput,
  InterviewQuestionInput,
  MissingItem,
  Monitoring,
  Paged,
  PersonRow,
  Progress,
  Questions,
  RulesInput,
  SkillInput,
  Template,
  TemplateStep,
  TestQuestionInput,
} from '../types';

type Options = { signal?: AbortSignal };

/** Empty values are left out, so the server uses its own default. */
export function toQuery(params: Record<string, string | number | boolean | null | undefined>): string {
  const query = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== '' && value !== null && value !== undefined) query.set(key, String(value));
  }
  const text = query.toString();
  return text ? `?${text}` : '';
}

export type CampaignListParams = { search?: string; status?: CampaignStatus; page: number; page_size: number };
export type ApplicationListParams = {
  search?: string;
  stage?: string;
  job_id?: string;
  source?: string;
  candidate_type?: string;
  page: number;
  page_size: number;
};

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
  suggest: (id: string, jobId: string) => api.post<{ job_id: string }>(part(id, 'suggestions', jobId)),
  backgroundJob: (id: string, options?: Options) => api.get<BackgroundJob>(CAMPAIGNS.BACKGROUND_JOB(id), options),
  saveSkills: (id: string, jobId: string, updatedAt: string, skills: SkillInput[]) =>
    api.put<Campaign>(part(id, 'skills', jobId), { updated_at: updatedAt, skills }),
  saveSteps: (id: string, jobId: string, updatedAt: string, steps: TemplateStep[]) =>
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

  // A published campaign
  qr: (id: string, options?: Options) => api.get<{ svg: string }>(CAMPAIGNS.PART(id, 'qr'), options),
  progress: (id: string, options?: Options) => api.get<Progress>(CAMPAIGNS.PART(id, 'progress'), options),
  applications: (id: string, params: ApplicationListParams, options?: Options) =>
    api.get<Paged<ApplicationItem>>(`${CAMPAIGNS.PART(id, 'applications')}${toQuery(params)}`, options),
  addPerson: (id: string, jobId: string, row: PersonRow) =>
    api.post<AddResult>(CAMPAIGNS.PART(id, 'uploads/confirm'), { job_id: jobId, rows: [row] }),

  // One application
  application: (id: string, options?: Options) => api.get<ApplicationDetail>(APPLICATIONS.ONE(id), options),
  decisions: (id: string, options?: Options) =>
    api.get<{ items: Decision[] }>(APPLICATIONS.PART(id, 'decisions'), options),
  decide: (id: string, decision: DecisionInput) =>
    api.post<{ unchecked_warnings: number; message_queued: boolean }>(APPLICATIONS.PART(id, 'decisions'), decision),
  resumeLink: (id: string) => api.get<{ url: string }>(APPLICATIONS.PART(id, 'resume/link')),
  personalLink: (id: string) => api.post<{ url: string; expires_at: string }>(APPLICATIONS.PART(id, 'personal-link')),
};
