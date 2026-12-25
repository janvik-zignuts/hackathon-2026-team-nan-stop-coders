import { api } from '@/lib/api/client';
import { notConnected } from '@/lib/api/notConnected';
import { toQuery } from '@/lib/api/toQuery';
import { urls } from '@/lib/api/urls';
import type { Stage } from '@/lib/candidateStage';
import type { Paged } from '@/lib/pagination';

import type { CandidateInput } from '../schema';
import type {
  Candidate,
  CandidateListItem,
  ImportFile,
  ImportRow,
  InterviewMode,
  InviteSetup,
  OpenJob,
  ResumeResult,
  ScreenSetup,
} from '../types';

type RequestOptions = { signal?: AbortSignal };

export type CandidateListParams = {
  search?: string;
  stage?: Stage;
  job_id?: string | null;
  page: number;
  page_size: number;
};
export type SendInviteVariables = { id: string; templateId: string; mode: InterviewMode };

type DirectCandidateService = {
  detail: (id: string, options?: RequestOptions) => Promise<Candidate>;
  openJobs: (options?: RequestOptions) => Promise<OpenJob[]>;
  readResume: (file: File) => Promise<ResumeResult>;
  create: (input: CandidateInput) => Promise<Candidate>;
  update: (id: string, input: CandidateInput) => Promise<Candidate>;
  readImportFile: (file: File) => Promise<ImportFile>;
  importRows: (rows: ImportRow[]) => Promise<{ savedCount: number }>;
  inviteSetup: (id: string, options?: RequestOptions) => Promise<InviteSetup>;
  sendInvite: (variables: SendInviteVariables) => Promise<Candidate>;
  screenSetup: (id: string, options?: RequestOptions) => Promise<ScreenSetup>;
  checkScreens: (id: string) => Promise<ScreenSetup>;
  startInterview: (id: string) => Promise<Candidate>;
};

// Adding people outside a campaign is not connected yet. They are added in a campaign until then.
const directCandidateService: DirectCandidateService = {
  detail: notConnected,
  openJobs: notConnected,
  readResume: notConnected,
  create: notConnected,
  update: notConnected,
  readImportFile: notConnected,
  importRows: notConnected,
  inviteSetup: notConnected,
  sendInvite: notConnected,
  screenSetup: notConnected,
  checkScreens: notConnected,
  startInterview: notConnected,
};

export const candidatesService = {
  /** Without `include_closed` the API leaves out everyone who is selected or rejected. */
  list: (params: CandidateListParams, options?: RequestOptions) =>
    api.get<Paged<CandidateListItem>>(
      `${urls.CANDIDATES.LIST}${toQuery({ ...params, include_closed: true })}`,
      options,
    ),
  ...directCandidateService,
};
