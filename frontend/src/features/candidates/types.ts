import type { IllustrationName } from '@/components/illustration';
import type { CandidateStatus } from '@/lib/candidateStatus';

export type CandidateSkill = {
  name: string;
  /** False when a person added it. */
  isFromResume: boolean;
};

/** The details that reading a resume can fill in. */
export type ResumeDetails = {
  name: string;
  email: string;
  phone: string;
  city: string;
  experience: string;
  role: string;
  company: string;
};

export type ResumeResult = { fileName: string; details: ResumeDetails; skills: string[] };

/** One skill the job needs, and what the resume says about it. */
export type SkillMatch = { skill: string; isFound: boolean; evidence: string };

/** Empty text means the detail is not known. */
export type Candidate = ResumeDetails & {
  id: string;
  /** Title of the job they apply for. */
  job: string;
  notice: string;
  source: string;
  linkedin: string;
  site: string;
  note: string;
  resumeFile: string | null;
  /** What the resume said, to mark the details that still match it. */
  resumeDetails: ResumeDetails | null;
  skills: CandidateSkill[];
  /** 0 to 100 */
  matchPercent: number;
  skillMatches: SkillMatch[];
  /** Out of 100. null until the interview is scored. */
  score: number | null;
  status: CandidateStatus;
  /** ISO time */
  addedAt: string;
  addedBy: string;
};

export type CandidateList = {
  items: Candidate[];
  /** How many recent candidates the search and the status choose from. */
  recentCount: number;
  /** Everyone in the organisation. */
  total: number;
  openJobCount: number;
};

/** A job that takes candidates, with the skills it needs. */
export type OpenJob = { title: string; skills: string[] };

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

export type ImportFile = {
  fileName: string;
  rows: ImportRow[];
  /** Lower case. A row with one of these is already in the list. */
  existingEmails: string[];
};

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

/** One row of `GET /candidates`. */
export type CandidateListItem = {
  application_id: string;
  candidate_id: string;
  name: string;
  email: string;
  type: 'NORMAL' | 'CAMPAIGN';
  source: string;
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

/** An open job for the position picker. Kept separate from the demo `OpenJob` above. */
export type JobOption = { id: string; title: string };

/** A job's skill names, for the match preview while adding a candidate. */
export type JobSkills = { id: string; title: string; skills: string[] };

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

export type CandidateCreateInput = {
  job_id: string;
  resume_reading_id?: string;
  linkedin_url?: string;
  portfolio_url?: string;
  name: string;
  email: string;
  phone?: string;
  city?: string;
  experience_band: ExperienceBand;
  current_role?: string;
  current_company?: string;
  notice_period?: NoticePeriod;
  found_via?: FoundVia;
  skills: SkillItem[];
  team_note?: string;
  consent: true;
};

/** `PATCH /candidates/{application_id}`. Send only what changed; `job_id` may also change. */
export type CandidateUpdateInput = Partial<Omit<CandidateCreateInput, 'consent'>>;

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
  match_status: ReadingStatus;
  match_score: number | null;
  items: ResumeMatchItem[];
  skills_changed: boolean;
  is_simulated: boolean;
};

/** `GET /applications/{application_id}/resume/link`. Valid 5 minutes; ask again after that, do not store it. */
export type FileLink = { url: string; expires_at: string };
