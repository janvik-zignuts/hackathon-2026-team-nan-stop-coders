import type { CandidateSource, Stage } from '@/lib/candidateStage';
import type { CodeLanguage } from '@/lib/codeLanguages';
import type { InterviewerRole } from '@/lib/interviewerRole';
import type { ProjectFile } from '@/lib/projectFiles';
import type { StepKind } from '@/lib/roundKind';
import type { WorkField } from '@/lib/workFields';

export const CAMPAIGN_STATUSES = ['draft', 'published', 'paused', 'closed'] as const;
export const PROOFS = ['know', 'explain', 'make'] as const;
export const STEP_KINDS = ['test', 'interview', 'work_task', 'group_discussion'] as const satisfies readonly StepKind[];
export const INTERVIEWER_ROLES = [
  'hr',
  'technical',
  'domain',
  'manager',
  'culture',
] as const satisfies readonly InterviewerRole[];
export const SKILL_NEEDS = ['required', 'preferred'] as const;
export const EMPLOYMENT_TYPES = ['full_time', 'part_time', 'contract', 'internship'] as const;

export type CampaignStatus = (typeof CAMPAIGN_STATUSES)[number];
/** How a person proves a skill. Each one leads to a kind of round. */
export type Proof = (typeof PROOFS)[number];
export type SkillNeed = (typeof SKILL_NEEDS)[number];
export type EmploymentType = (typeof EMPLOYMENT_TYPES)[number];
export type FirstStepAccess = 'open' | 'approval';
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
  role: InterviewerRole;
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
/** One candidate discusses a topic with AI people, before the interview in the same call. */
export type AiDiscussion = {
  topic_source: 'fixed' | 'bank' | 'choose_at_plan';
  topic_id: string | null;
  topic: string;
  brief: string;
  /** Part of the minutes of the round. */
  minutes: number;
  /** Share of the score of the round, in percent. */
  round_weight: number;
  /** Only used when `participants` is empty. */
  participant_count: number;
  participants: unknown[];
  /** Null: no moderator. Left out: the standard one. */
  moderator?: unknown;
};
export type InterviewSetup = {
  interviewers: Interviewer[];
  resume_percent: number;
  /** Null: the round has none. */
  group_discussion?: AiDiscussion | null;
  /** No screen shows this yet. Saving sends it back as it was, because leaving it out removes it. */
  proctoring?: unknown;
};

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
  /** Someone applied or was invited: skills, rounds and questions are read only for good. */
  is_locked: boolean;
  /** The suggestions are prepared examples, not from AI. */
  suggestions_simulated: boolean;
  suggestion_job: AiJob | null;
  /** A person confirmed the whole setup. It is read only until it is opened again. */
  finalised_at: string | null;
  /** Only in a draft: the opening itself has a newer setup than the copy in this campaign. */
  can_update_from_opening?: boolean;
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

/** A position that stays in the campaign. What is left out keeps its value. */
export type PositionInput = { job_id: string; status?: PositionStatus };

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

export const SUBMIT_WAYS = ['text', 'file', 'link', 'code', 'project'] as const;
export const FILE_TYPES = ['pdf', 'image', 'document', 'sheet'] as const;
/** How people hand in a work task. */
export type SubmitWay = (typeof SUBMIT_WAYS)[number];
export type FileType = (typeof FILE_TYPES)[number];

/** A file for the candidates. */
export type TaskFile = { id: string; filename: string; mime_type: string; size: number };

export type CodeProblem = {
  title: string;
  description: string;
  /** Code to start from, for each allowed language. */
  starter: Partial<Record<CodeLanguage, string>>;
  sample_tests: { input: string; output: string }[];
  hidden_tests: { input: string; output: string }[];
};

export type ProjectContent = {
  kit: string;
  starter_files: ProjectFile[];
  hidden_tests: ProjectFile[];
  solution: ProjectFile[];
  /** How many hidden tests a right solution passed. Null: not checked, or the check failed. */
  test_count: number | null;
  check_problems: string[];
};

/** What a project can be built with. Everything is installed, because a project has no internet. */
export type ProjectKits = {
  items: { kit: string; name: string; includes: string; rules: string }[];
  /** False while projects cannot run. They are not offered then. */
  can_run: boolean;
};

/** One line of the scoring guide. */
export type Criterion = {
  skill_id: string;
  text: string;
  marks: number;
  /** The hidden tests give this mark. */
  by_tests: boolean;
  /** With `by_tests`: the number of one coding problem, from 1. Null: all of them together. */
  problem: number | null;
};

export type WorkTaskContent = {
  kind: 'work_task';
  brief: string;
  attachments: TaskFile[];
  submit_as: SubmitWay[];
  file_types: FileType[];
  code_tasks: CodeProblem[];
  project: ProjectContent | null;
  criteria: Criterion[];
};

/** What a group of candidates discusses. The time is `minutes` of the round. */
export type DiscussionContent = {
  kind: 'group_discussion';
  topic: string;
  background: string;
  min_people: number;
  max_people: number;
  criteria: Criterion[];
};

export type RoundContent = WorkTaskContent | DiscussionContent;

export type Round = HiringStep & {
  /** Only for a round without questions, once it is written. */
  content: RoundContent | null;
  test_questions: { id: string }[];
  interview_questions: { id: string }[];
  problems: string[];
  warnings: string[];
  /** False while candidates cannot take this kind of round. The opening cannot be finalised with it. */
  can_run: boolean;
  writing_job: AiJob | null;
  /** The last check of the hidden tests of a project. */
  checking_job: AiJob | null;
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

/** What adding an opening gives back. */
export type AddedPosition = { job_id: string; campaign: Campaign };
export type ReviewerOption = Person & { roles: string[] };

export type MissingItem = {
  step: 'job' | 'suggestions' | 'rounds' | 'questions' | 'review';
  job_id: string | null;
  text: string;
};

export type Notice = { title: string; version: number; sections: { heading: string; items: string[] }[] };
export type CampaignNotice = { data_notice: Notice; steps: { step_id: string; kind: StepKind; notice: Notice }[] };

export type CampaignProgress = {
  applied: number;
  /** Null when no position has this step. */
  tested: number | null;
  interviewed: number | null;
  selected: number;
  on_hold: number;
  stages: Partial<Record<Stage, number>>;
  sources: Record<CandidateSource, number>;
  jobs: (PositionBrief & { applied: number })[];
};

/** An opening of the organisation, from `GET /jobs`. */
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
  /** Finalised and not closed, so a campaign can use it. */
  is_ready: boolean;
  created_at: string;
};

/** `GET /jobs/{job_id}`: the same opening with everything that a campaign shows of it. */
export type SavedPositionDetail = SavedPosition & {
  description: string;
  industry: string;
  requirements: string[];
  skills: { name: string; need: SkillNeed }[];
};

export type SavedPositionQuery = { search: string; is_ready: true; page: number; page_size: number };

/** A topic of Verviq or of the organisation itself, to copy into a group discussion. */
export type DiscussionTopic = {
  id: string;
  title: string;
  /** Background for the group. Can be empty. */
  description: string;
  /** Null: fits every field of work. */
  field: WorkField | null;
  minutes: number;
};
export type DiscussionTopicQuery = { search: string; page: number; page_size: number };

/** `GET /jobs/{job_id}/setup`: where the skills, rounds and questions of an opening are. */
export type OpeningSetup = {
  job_id: string;
  /** The campaign that holds them, which no list shows. Null until the setup was started. */
  campaign_id: string | null;
  status: CampaignStatus | null;
  is_ready: boolean;
  /** Someone joined, so the skills and rounds can no longer change. */
  is_locked: boolean;
  /** People who were added to the opening and wait until it is finalised. */
  waiting_count: number;
};
