import type { IllustrationName } from '@/components/illustration';

/** One row of an imported file. Every value is text, and may be empty or wrong. */
export type ImportRow = {
  key: number;
  name: string;
  email: string;
  phone: string;
  city: string;
  job: string;
  experience: string;
  role: string;
  company: string;
  notice: string;
  /** With commas between them. */
  skills: string;
};

export type ImportFile = { fileName: string; rows: ImportRow[] };

/** One row of `POST /candidates/imports/check`. */
export type ImportRowResult = {
  /** Position in the list that was sent, from 1. */
  row: number;
  ready: boolean;
  /** Ready to show, such as "Needs email". */
  problems: string[];
};

/** A row that was ready when it was checked, but could not be added any more. */
export type SkippedImportRow = Pick<ImportRow, 'name' | 'email'> & { problems: string[] };

export type ImportResult = { added: number; skipped: SkippedImportRow[] };

export type InterviewMode = 'one_screen' | 'three_computers';

export type InviteSetup = {
  link: string;
  /** ISO time */
  worksUntil: string;
  templates: { id: string; label: string }[];
  /** The template made for this candidate's job. */
  suggestedTemplateId: string;
  creditsLeft: number;
};

export type Station = {
  number: number;
  position: string;
  interviewer: string;
  picture: IllustrationName;
  isReady: boolean;
  detail: string;
};

export type ScreenSetup = {
  /** Page to open on each computer. */
  address: string;
  code: string;
  codeMinutes: number;
  creditsLeft: number;
  stations: Station[];
};

/** Where an application is in the hiring flow, in the real API. */
export type CandidateStage = 'applied' | 'test' | 'interview' | 'selected' | 'rejected';

/** How the candidate came in. */
export type CandidateSource =
  'HR_MANUAL' | 'PUBLIC_LINK' | 'CSV_IMPORT' | 'REFERRAL' | 'LINKEDIN' | 'JOB_PORTAL' | 'ATS_IMPORT' | 'OTHER';

/** One row of `GET /candidates`. */
export type CandidateListItem = {
  application_id: string;
  candidate_id: string;
  name: string;
  email: string;
  type: 'NORMAL' | 'CAMPAIGN';
  source: CandidateSource;
  /** Swagger has this as always present; kept nullable here in case a record is missing one. */
  job: { id: string; name: string } | null;
  campaign: { id: string; name: string } | null;
  stage: CandidateStage;
  on_hold: boolean;
  is_closed: boolean;
  /** 0 to 100. `null` until the resume is read. */
  match_score: number | null;
  /** ISO time */
  created_at: string;
};

export type CandidateListResponse = { items: CandidateListItem[]; total: number; page: number; page_size: number };

export type CandidateListQuery = {
  search?: string;
  job_id?: string;
  campaign_id?: string;
  type?: 'NORMAL' | 'CAMPAIGN';
  stage?: CandidateStage;
  include_closed?: boolean;
  sort?: 'newest' | 'name';
  page?: number;
  page_size?: number;
};

// --- Direct hiring (adding a candidate to a job, with no campaign). See `candidate-onboarding-fe-guide.md`. ---

export type ExperienceBand = 'under_1' | '1_to_2' | '2_to_4' | '5_plus';
export type NoticePeriod = 'now' | '15_days' | '30_days' | '60_days' | '90_days';
export type FoundVia = 'job_site' | 'referral' | 'campus' | 'company_website' | 'agency';

/** One skill on a real candidate. `from_resume` is false once a person added it by hand. */
export type SkillItem = { name: string; from_resume: boolean };

/** An open job for the position picker. */
export type JobOption = { id: string; title: string };

/** A skill the job asks for. A required one counts twice in the match. */
export type NeededSkill = { name: string; need: 'required' | 'preferred' };

/** A job's skills, for the match preview while adding a candidate. */
export type JobSkills = { id: string; title: string; skills: NeededSkill[] };

export type ReadingStatus = 'waiting' | 'ready' | 'unreadable' | 'failed';

/** What `POST /resume-readings` fills in. Any value may be empty: leave that field blank. */
export type ReadingFields = {
  name: string;
  email: string;
  phone: string;
  city: string;
  experience_years: number | null;
  experience_band: ExperienceBand | null;
  current_role: string;
  current_company: string;
  linkedin_url: string;
  portfolio_url: string;
  skills: string[];
};

export type Reading = {
  reading_id: string;
  filename: string;
  status: ReadingStatus;
  /** Present only once `status` is `ready`. */
  fields: ReadingFields | null;
  is_simulated: boolean;
  used: boolean;
};

export type ReadResumeInput = {
  file: File;
  /** Stops the upload and the waiting, for example when the file is removed. */
  signal: AbortSignal;
  /** Called once when the reading takes longer than usual. */
  onSlow: () => void;
};

/** `GET /resume-readings/{id}/preview`. A DOCX comes as `text`, because browsers cannot show the file. */
export type ReadingPreview = {
  reading_id: string;
  filename: string;
  kind: 'pdf' | 'text' | 'none';
  /** Only for `pdf`. Works until `expires_at`, 5 minutes after it was made. */
  url: string | null;
  expires_at: string | null;
  text: string;
};

export type CandidateCreateInput = {
  job_id: string;
  resume_reading_id?: string | null;
  linkedin_url?: string;
  portfolio_url?: string;
  name: string;
  email: string;
  phone?: string;
  city?: string;
  experience_band: ExperienceBand;
  current_role?: string;
  current_company?: string;
  notice_period?: NoticePeriod | null;
  found_via?: FoundVia | null;
  skills: SkillItem[];
  team_note?: string;
  consent: true;
};

/** `POST /candidates/bulk`: up to 50 people for one job. */
export type CandidateBulkInput = { job_id: string; items: Omit<CandidateCreateInput, 'job_id'>[] };

export type CandidateBulkResult = {
  /** `index` is the position in the items that were sent, from 0. `problem` is ready to show. */
  items: { index: number; added: boolean; application_id: string | null; problem: string }[];
  added: number;
  skipped: number;
};

/** Work that the server does later. `done` and `failed` are final. */
export type BackgroundJobStatus = 'queued' | 'running' | 'done' | 'failed';

/** `PATCH /candidates/{application_id}`. Send only what changed; `job_id` may also change. */
export type CandidateUpdateInput = Partial<Omit<CandidateCreateInput, 'consent' | 'resume_reading_id'>>;

export type Ref = { id: string; name: string };

/** `GET /candidates/{application_id}`, and the answer of `POST`/`PATCH /candidates`. */
export type CandidateProfile = CandidateListItem & {
  phone: string;
  city: string;
  experience_years: number | null;
  experience_band: ExperienceBand | null;
  current_role: string;
  current_company: string;
  notice_period: NoticePeriod | null;
  found_via: FoundVia | null;
  linkedin_url: string;
  portfolio_url: string;
  skills: SkillItem[];
  team_note: string;
  consent_confirmed_at: string | null;
  has_resume: boolean;
  match_status: ReadingStatus | null;
  added_by: Ref | null;
  /** False once a test or interview has started, or for a campaign person. */
  can_change_job: boolean;
};

export type ResumeMatchResult = 'matched' | 'unclear' | 'missing';
export type ResumeMatchItem = { skill_id: string; skill_name: string; result: ResumeMatchResult; quote: string };

/** `GET /applications/{application_id}/resume`: the saved match, with evidence. */
export type ResumeMatch = {
  filename: string;
  match_status: ReadingStatus;
  match_score: number | null;
  items: ResumeMatchItem[];
  skills_changed: boolean;
  is_simulated: boolean;
};

/** `GET /applications/{application_id}/resume/link`. Valid 5 minutes; ask again after that, do not store it. */
export type FileLink = { url: string; expires_at: string };
