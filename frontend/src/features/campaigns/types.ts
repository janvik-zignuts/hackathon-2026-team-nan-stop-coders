// The API's own shapes (snake_case), so nothing is renamed on the way in or out.

export const CAMPAIGN_STATUSES = ['draft', 'published', 'paused', 'closed'] as const;
export type CampaignStatus = (typeof CAMPAIGN_STATUSES)[number];
export type CampaignTemplate = 'campus' | 'lateral' | 'sales' | 'blank';

export const EMPLOYMENT_TYPES = ['full_time', 'part_time', 'contract', 'internship'] as const;
export type EmploymentType = (typeof EMPLOYMENT_TYPES)[number];

export type StepKind = 'test' | 'interview';
export type SkillNeed = 'required' | 'preferred';
export type ApprovalPart = 'skills' | 'rules' | 'steps';
export type Monitoring = 'screen' | 'screen_camera';
export type FirstStepAccess = 'open' | 'approval';
export type BackgroundJobStatus = 'queued' | 'running' | 'done' | 'failed';

export const STAGES = ['applied', 'test', 'interview', 'selected', 'rejected'] as const;
export type Stage = (typeof STAGES)[number];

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
export type CandidateType = 'NORMAL' | 'CAMPAIGN';
export type RuleResult = 'met' | 'not_met' | 'unknown';

export type CampaignListItem = {
  id: string;
  /** Can be empty while a draft. */
  name: string;
  template: CampaignTemplate;
  jobs: { job_id: string; title: string }[];
  openings: number;
  opens_on: string | null;
  closes_on: string | null;
  status: CampaignStatus;
  setup_step: number;
  candidate_count: number;
  created_at: string;
};

export type Paged<T> = { items: T[]; total: number; page: number; page_size: number };

export type TemplateStep = { kind: StepKind; minutes: number; weight: number; pass_mark: number };
export type Template = { code: CampaignTemplate; title: string; notes: string; steps: TemplateStep[] };

export type Step = TemplateStep & { id: string; position: number; monitoring: Monitoring; notice_version: number };

export type CampaignJob = {
  job_id: string;
  title: string;
  description: string;
  department: string;
  employment_type: EmploymentType | null;
  experience_min: number | null;
  experience_max: number | null;
  openings: number;
  status: 'active' | 'inactive';
  /** False: only `openings` and `status` of this job can change here. */
  can_edit: boolean;
  steps: Step[];
};

export type ScoreGuide = { low?: string; middle?: string; high?: string };

export type Skill = {
  id: string;
  name: string;
  need: SkillNeed;
  weight: number;
  reason: string;
  score_guide: ScoreGuide;
  position: number;
};

export type Approval = { part: ApprovalPart; approved_by: { id: string; name: string }; approved_at: string };

export type BackgroundJob = { id: string; status: BackgroundJobStatus; error_code: string };

export type JobSetup = {
  job_id: string;
  skills: Skill[];
  approvals: Approval[];
  /** Someone has started a step: skills, steps and questions are read only. */
  is_locked: boolean;
  suggestions_simulated: boolean;
  suggestion_job: BackgroundJob | null;
};

export type Rules = {
  degrees: string[];
  year_from: number | null;
  year_to: number | null;
  min_marks: number | null;
  min_experience: number | null;
  locations: string[];
};

export type Setup = {
  setup_step: number;
  first_step_access: FirstStepAccess;
  jobs: JobSetup[];
  rules: Rules;
  rules_approval: Approval | null;
  monitoring: Monitoring | null;
  public_slug: string | null;
  public_url: string | null;
  has_applications: boolean;
  /** Sent back unchanged with the next save: the server refuses it when someone else saved first. */
  updated_at: string;
};

export type Campaign = {
  id: string;
  name: string;
  template: CampaignTemplate;
  description: string;
  jobs: CampaignJob[];
  openings: number;
  opens_on: string | null;
  closes_on: string | null;
  registration_enabled: boolean;
  status: CampaignStatus;
  created_at: string;
  rules_in_words: string[];
  /** null for people without `campaigns.update`. */
  setup: Setup | null;
};

export type JobInput = {
  job_id?: string;
  title?: string;
  description?: string;
  department?: string;
  employment_type?: EmploymentType | null;
  experience_min?: number | null;
  experience_max?: number | null;
  openings: number;
  status?: 'active' | 'inactive';
};

/** Send only what changed, with `updated_at`. */
export type CampaignUpdate = {
  updated_at: string;
  name?: string;
  description?: string;
  jobs?: JobInput[];
  registration_enabled?: boolean;
  opens_on?: string | null;
  closes_on?: string | null;
  setup_step?: number;
  first_step_access?: FirstStepAccess;
};

export type SkillInput = { id?: string; name: string; need: SkillNeed; weight: number; score_guide?: ScoreGuide };

export type RulesInput = Rules & { updated_at: string };

export type QuestionType = 'choice' | 'written' | 'case' | 'code';

export type TestQuestion = {
  id: string;
  type: QuestionType;
  body: string;
  marks: number;
  options: string[];
  correct_option: number | null;
  expected_points: string[];
  skill_id: string;
  source: 'ai' | 'person' | 'bank';
  approved_at: string | null;
  position: number;
};

export type AskedBy = 'hr' | 'domain' | 'manager';

export type InterviewQuestion = {
  id: string;
  skill_id: string;
  asked_by: AskedBy;
  body: string;
  follow_up: string;
  expected_points: string[];
  position: number;
};

export type Questions = {
  job_id: string;
  test_questions: TestQuestion[];
  interview_questions: InterviewQuestion[];
  locked: boolean;
};

export type TestQuestionInput = {
  type: Exclude<QuestionType, 'code'>;
  body: string;
  marks: number;
  options?: string[];
  correct_option?: number;
  expected_points?: string[];
  skill_id: string;
};

export type InterviewQuestionInput = {
  skill_id: string;
  asked_by: AskedBy;
  body: string;
  follow_up?: string;
};

/** A step of the setup that still has something to do. */
export type MissingItem = { step: 'job' | 'suggestions' | 'questions'; job_id: string | null; text: string };

export type Progress = {
  applied: number;
  tested: number | null;
  interviewed: number | null;
  selected: number;
  on_hold: number;
  stages: Partial<Record<Stage, number>>;
  sources: Partial<Record<CandidateSource, number>>;
  jobs: { job_id: string; title: string; applied: number }[];
};

export type ScoreSummary = {
  status: 'complete' | 'incomplete' | 'not_started';
  total: number | null;
};

export type NextAction = { code: string; text: string; who: 'team' | 'candidate' | 'nobody' };

export type ApplicationItem = {
  id: string;
  name: string;
  email: string;
  job: { job_id: string; title: string };
  applied_at: string;
  candidate_type: CandidateType;
  source: CandidateSource;
  stage: Stage;
  on_hold: boolean;
  version: number;
  rule_result: RuleResult;
  withdrawn: boolean;
  resume_match_score: number | null;
  score: ScoreSummary | null;
  marks_hidden: boolean;
  warnings_to_check: number;
  next_action: NextAction;
};

export type ApplicationDetail = {
  id: string;
  campaign_id: string;
  campaign_name: string;
  job: { job_id: string; title: string };
  name: string;
  email: string;
  phone: string;
  degree: string;
  graduation_year: number | null;
  marks_percent: number | null;
  experience_years: number | null;
  location: string;
  candidate_type: CandidateType;
  source: CandidateSource;
  applied_at: string;
  withdrawn_at: string | null;
  stage: Stage;
  on_hold: boolean;
  version: number;
  rule: {
    result: RuleResult;
    reasons: { result: RuleResult; expected: string; actual: string }[];
    override_reason: string | null;
  };
  next_action: NextAction;
  marks_hidden: boolean;
  score: ScoreSummary | null;
  steps: {
    step_id: string;
    kind: StepKind;
    minutes: number;
    weight: number;
    pass_mark: number;
    score: number | null;
    below_pass_mark: boolean;
    finished: boolean;
    left_out: boolean;
  }[];
  warnings_to_check: number;
  window: { starts_at: string; ends_at: string; time_zone: string; missed: boolean } | null;
  allowed: { can_decide: boolean; next_step: { id: string; kind: StepKind } | null };
  previous_id: string | null;
  next_id: string | null;
};

export type DecisionOutcome = 'move_forward' | 'hold' | 'end_hold' | 'select' | 'reject';

export type DecisionInput = {
  outcome: DecisionOutcome;
  version: number;
  reason?: string;
  confirm?: boolean;
  window?: { starts_at: string; ends_at: string; time_zone: string };
};

export type Decision = {
  id: string;
  outcome: DecisionOutcome;
  reason: string;
  from_stage: Stage;
  to_stage: Stage;
  /** The person's name. */
  decided_by: string | null;
  created_at: string;
};

export type AddResult = {
  added: number;
  skipped: number;
  skipped_rows: { row: number; name: string; email: string; problems: string[] }[];
};

export type PersonRow = {
  name: string;
  email: string;
  phone: string;
  degree: string;
  year: string;
  marks: string;
  experience: string;
  location: string;
  source: CandidateSource;
};
