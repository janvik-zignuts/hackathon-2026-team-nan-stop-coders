export const CAMPAIGN_STATUSES = ['draft', 'published', 'paused', 'closed'] as const;
export const PROOFS = ['know', 'explain', 'handle_person', 'make', 'do_physically'] as const;
export const STEP_KINDS = ['test', 'interview', 'roleplay', 'work_task', 'external'] as const;
export const INTERVIEWER_ROLES = ['hr', 'technical', 'domain', 'manager', 'culture'] as const;
export const SKILL_NEEDS = ['required', 'preferred'] as const;
export const EMPLOYMENT_TYPES = ['full_time', 'part_time', 'contract', 'internship'] as const;

export type CampaignStatus = (typeof CAMPAIGN_STATUSES)[number];
/** How a person proves a skill. Each one leads to a kind of round. */
export type Proof = (typeof PROOFS)[number];
export type SkillNeed = (typeof SKILL_NEEDS)[number];
export type EmploymentType = (typeof EMPLOYMENT_TYPES)[number];
export type FirstStepAccess = 'open' | 'approval';
/** The API calls a round a step. */
export type StepKind = (typeof STEP_KINDS)[number];
export type Monitoring = 'screen' | 'screen_camera';
export type ApprovalPart = 'skills' | 'rules' | 'steps';
/** Whether new people can apply for a position in this campaign. */
export type PositionStatus = 'active' | 'inactive';
/** The backend calls a position a job. */
export type JobStatus = 'draft' | 'active' | 'closed';

export type Page<T> = { items: T[]; total: number; page: number; page_size: number };

export type PositionBrief = { job_id: string; title: string };

export type CampaignListItem = {
  id: string;
  /** Can be empty while a draft. */
  name: string;
  jobs: PositionBrief[];
  openings: number;
  opens_on: string | null;
  closes_on: string | null;
  status: CampaignStatus;
  setup_step: number;
  candidate_count: number;
  created_at: string;
};

export type CampaignListQuery = {
  search: string;
  status: CampaignStatus | undefined;
  page: number;
  page_size: number;
};

/** One interviewer, and the part of the interview that this one leads. */
export type Interviewer = {
  role: (typeof INTERVIEWER_ROLES)[number];
  section: string;
  focus: string;
  minutes: number | null;
  weight: number | null;
  max_questions: number | null;
  max_follow_ups: number;
  name: string;
  voice: string | null;
  tone: string | null;
  strictness: string;
  extra_question_skill: string;
};
export type InterviewSetup = { interviewers: Interviewer[]; resume_percent: number };

export type HiringStep = {
  id: string;
  kind: StepKind;
  name: string;
  reason: string;
  skill_ids: string[];
  topics: string[];
  minutes: number;
  weight: number;
  pass_mark: number;
  approved_at: string | null;
  interview_setup: InterviewSetup | null;
  position: number;
  monitoring: Monitoring;
  notice_version: number;
};

export type Position = PositionBrief & {
  description: string;
  industry: string;
  requirements: string[];
  department: string;
  employment_type: EmploymentType | null;
  experience_min: number | null;
  experience_max: number | null;
  openings: number;
  status: PositionStatus;
  job_status: JobStatus;
  /** False: only the openings and the status can change, and the title with `can_edit_title`. */
  can_edit: boolean;
  can_edit_title: boolean;
  steps: HiringStep[];
};

export type ScoreGuide = { low: string; middle: string; high: string };

export type Skill = {
  id: string;
  name: string;
  need: SkillNeed;
  weight: number;
  reason: string;
  topics: string[];
  proof: Proof | null;
  score_guide: ScoreGuide;
  position: number;
};

export type Rules = {
  degrees: string[];
  year_from: number | null;
  year_to: number | null;
  min_marks: number | null;
  min_experience: number | null;
  locations: string[];
};

export type Person = { id: string; name: string };
export type Approval = { part: ApprovalPart; approved_by: Person; approved_at: string };

export type AiJob = {
  id: string;
  kind: string;
  subject_type: string;
  subject_id: string;
  status: 'queued' | 'running' | 'done' | 'failed';
  error_code: string;
  created_at: string;
  started_at: string | null;
  finished_at: string | null;
};

export type PositionSetup = {
  job_id: string;
  skills: Skill[];
  approvals: Approval[];
  /** Someone applied or was invited: details, skills, rounds and questions are read only for good. */
  is_locked: boolean;
  /** The suggestions are prepared examples, not from AI. */
  suggestions_simulated: boolean;
  suggestion_job: AiJob | null;
  /** A person confirmed the whole setup. It is read only until it is opened again. */
  finalised_at: string | null;
};

export type CampaignSetup = {
  setup_step: number;
  first_step_access: FirstStepAccess;
  jobs: PositionSetup[];
  rules: Rules;
  rules_approval: Approval | null;
  monitoring: Monitoring | null;
  reviewers: Person[];
  public_slug: string | null;
  public_url: string | null;
  copied_from_id: string | null;
  published_at: string | null;
  closed_at: string | null;
  has_applications: boolean;
  /** Send it back as the same text. A `Date` would lose the microseconds, and every save would fail. */
  updated_at: string;
};

export type Campaign = {
  id: string;
  name: string;
  description: string;
  jobs: Position[];
  openings: number;
  opens_on: string | null;
  closes_on: string | null;
  registration_enabled: boolean;
  status: CampaignStatus;
  created_at: string;
  rules_in_words: string[];
  /** Null for people without `campaigns.update`. */
  setup: CampaignSetup | null;
};

/** A campaign that this person may change. */
export type EditableCampaign = Campaign & { setup: CampaignSetup };

export type PositionDetails = {
  title: string;
  description: string;
  industry: string;
  requirements: string[];
  department: string;
  employment_type: EmploymentType | null;
  experience_min: number | null;
  experience_max: number | null;
};

/** Without `job_id` a new position is created. With it, only what changed is sent. */
export type PositionInput = Partial<PositionDetails> & {
  job_id?: string;
  openings?: number;
  status: PositionStatus;
};

export type CampaignChanges = Partial<{
  name: string;
  description: string;
  jobs: PositionInput[];
  registration_enabled: boolean;
  opens_on: string | null;
  closes_on: string | null;
  setup_step: number;
  first_step_access: FirstStepAccess;
}>;

export type SkillInput = {
  id?: string;
  name: string;
  need: SkillNeed;
  weight: number;
  topics: string[];
  proof?: Proof;
  score_guide: ScoreGuide;
};
/** Always with the `id` of a saved round. Without it, the round and its content are replaced. */
export type RoundInput = {
  id?: string;
  kind: StepKind;
  name: string;
  skill_ids: string[];
  topics: string[];
  minutes: number;
  weight: number;
  pass_mark: number;
};

export type Round = HiringStep & {
  test_questions: { id: string }[];
  interview_questions: { id: string }[];
  problems: string[];
  warnings: string[];
  /** False while candidates cannot take this kind of round. It blocks publishing. */
  can_run: boolean;
  writing_job: AiJob | null;
};

/** Everything from the rounds to the final review of one position. */
export type PositionRounds = {
  job_id: string;
  rounds: Round[];
  skills_approved: boolean;
  rounds_approved: boolean;
  plan_problems: string[];
  plan_job: AiJob | null;
  missing: MissingItem[];
  publish_problems: string[];
  finalised_at: string | null;
  is_locked: boolean;
  /** The `updated_at` of the campaign's setup. */
  campaign_updated_at: string;
};

/** What copying a position gives back. */
export type AddedPosition = { job_id: string; campaign: Campaign };
export type ReviewerOption = Person & { roles: string[] };

export type MissingItem = {
  step: 'job' | 'suggestions' | 'rounds' | 'questions' | 'review';
  job_id: string | null;
  text: string;
};

export type Notice = { title: string; version: number; sections: { heading: string; items: string[] }[] };
export type CampaignNotice = { data_notice: Notice; steps: { step_id: string; kind: StepKind; notice: Notice }[] };

export const CANDIDATE_SOURCES = [
  'HR_MANUAL',
  'PUBLIC_LINK',
  'CSV_IMPORT',
  'REFERRAL',
  'LINKEDIN',
  'JOB_PORTAL',
  'ATS_IMPORT',
  'OTHER',
] as const;
export type CandidateSource = (typeof CANDIDATE_SOURCES)[number];

export type CampaignProgress = {
  applied: number;
  /** Null when no position has this step. */
  tested: number | null;
  interviewed: number | null;
  selected: number;
  on_hold: number;
  stages: { applied: number; test: number; interview: number; selected: number; rejected: number };
  sources: Record<CandidateSource, number>;
  jobs: (PositionBrief & { applied: number })[];
};

/** A position of the organisation, from `GET /jobs`. */
export type SavedPosition = {
  id: string;
  title: string;
  department: string;
  employment_type: EmploymentType | null;
  experience_min: number | null;
  experience_max: number | null;
  openings: number;
  status: JobStatus;
  skill_count: number;
  active_applications: number;
  created_at: string;
};
