import * as z from 'zod';

import { EMPLOYMENT_TYPES, INTERVIEWER_ROLES, PROOFS, SKILL_NEEDS, STEP_KINDS } from './types';
import type {
  Campaign,
  CampaignChanges,
  EditableCampaign,
  HiringStep,
  Interviewer,
  InterviewSetup,
  Position,
  PositionDetails,
  RoundInput,
  Rules,
  Skill,
  SkillInput,
} from './types';
import { findDescriptionProblem } from '@/lib/jobDescription';

// The limits are those of the backend: `campaigns/schemas.py` and `jobs/schemas.py`. A draft accepts an empty
// name there, but publishing does not, so it is asked for at once.

const nameField = z.string().trim().min(2, 'Use at least 2 characters.').max(120, 'Use 120 characters or fewer.');

/** A whole number typed as text. */
const wholeNumber = (min: number, max: number) => {
  const message = `Use a whole number from ${min} to ${max.toLocaleString('en-IN')}.`;
  return z
    .string()
    .trim()
    .refine((value) => /^\d{1,6}$/.test(value) && Number(value) >= min && Number(value) <= max, { error: message })
    .transform(Number);
};

/** A number typed as text, or empty for null. */
const optionalNumber = (min: number, max: number, decimals: number) => {
  const pattern = decimals ? new RegExp(`^\\d+(\\.\\d{1,${decimals}})?$`) : /^\d+$/;
  const message = decimals
    ? `Use a number from ${min} to ${max}, with ${decimals === 1 ? '1 decimal' : `${decimals} decimals`} or fewer.`
    : `Use a whole number from ${min} to ${max}.`;
  return z
    .string()
    .trim()
    .refine((value) => !value || (pattern.test(value) && Number(value) >= min && Number(value) <= max), {
      error: message,
    })
    .transform((value) => (value ? Number(value) : null));
};

const toText = (value: number | null) => (value === null ? '' : String(value));

// New campaign

export const newCampaignSchema = z.object({ name: nameField });
export type NewCampaignInput = z.input<typeof newCampaignSchema>;

// Details

export const detailsSchema = z
  .object({
    name: nameField,
    description: z.string().max(20_000, 'Use 20,000 characters or fewer.'),
    opens_on: z.string().min(1, 'Choose the first day to apply.'),
    closes_on: z.string().min(1, 'Choose the last day to apply.'),
    registration_enabled: z.boolean(),
    first_step_access: z.enum(['open', 'approval']),
  })
  .refine(({ opens_on, closes_on }) => !opens_on || !closes_on || closes_on >= opens_on, {
    path: ['closes_on'],
    message: 'Choose the opening date or a later one.',
  });
export type DetailsInput = z.input<typeof detailsSchema>;
export type DetailsOutput = z.output<typeof detailsSchema>;
export const detailsFields = [
  'name',
  'description',
  'opens_on',
  'closes_on',
  'registration_enabled',
  'first_step_access',
] as const satisfies readonly (keyof DetailsInput)[];

export const toDetailsInput = (campaign: EditableCampaign): DetailsInput => ({
  name: campaign.name,
  description: campaign.description,
  opens_on: campaign.opens_on ?? '',
  closes_on: campaign.closes_on ?? '',
  registration_enabled: campaign.registration_enabled,
  first_step_access: campaign.setup.first_step_access,
});

/** Only what is different, because some fields are locked after publishing. */
export function getDetailChanges(campaign: EditableCampaign, values: DetailsOutput): CampaignChanges {
  const saved = toDetailsInput(campaign);
  return Object.fromEntries(
    Object.entries(values).filter(([name, value]) => saved[name as keyof DetailsInput] !== value),
  );
}

/** A list of short texts, typed one by one. */
const textList = (most: number, length: number) =>
  z
    .array(z.string().trim().min(1).max(length, `Use ${length} characters or fewer.`))
    .max(most, `Keep ${most} or fewer.`);

// One position

const positionObject = z.object({
  title: z.string().trim().min(2, 'Use at least 2 characters.').max(255, 'Use 255 characters or fewer.'),
  description: z
    .string()
    .max(20_000, 'Use 20,000 characters or fewer.')
    .superRefine((value, context) => {
      const problem = findDescriptionProblem(value);
      if (problem) context.addIssue({ code: 'custom', message: problem });
    }),
  industry: z.string().trim().max(200, 'Use 200 characters or fewer.'),
  requirements: textList(20, 300),
  department: z.string().trim().max(100, 'Use 100 characters or fewer.'),
  employment_type: z.enum([...EMPLOYMENT_TYPES, '']).transform((value) => (value === '' ? null : value)),
  experience_min: optionalNumber(0, 60, 1),
  experience_max: optionalNumber(0, 60, 1),
  openings: wholeNumber(1, 100_000),
});
export const positionSchema = positionObject.refine(
  ({ experience_min: min, experience_max: max }) => min === null || max === null || max >= min,
  { path: ['experience_max'], message: 'Use the lowest experience or more.' },
);
/** For a position whose details are fixed: an old value must not block a change of the title or the openings. */
export const fixedPositionSchema = z.object({ ...positionObject.shape, description: z.string() });
export type PositionFormInput = z.input<typeof positionSchema>;
export type PositionFormOutput = z.output<typeof positionSchema>;
export const positionFields = positionObject.keyof().options;

export const toPositionInput = (position: Position | null): PositionFormInput => ({
  title: position?.title ?? '',
  description: position?.description ?? '',
  industry: position?.industry ?? '',
  requirements: position?.requirements ?? [],
  department: position?.department ?? '',
  employment_type: position?.employment_type ?? '',
  experience_min: toText(position?.experience_min ?? null),
  experience_max: toText(position?.experience_max ?? null),
  openings: String(position?.openings ?? 1),
});

const DETAIL_NAMES = [
  'title',
  'description',
  'industry',
  'requirements',
  'department',
  'employment_type',
  'experience_min',
  'experience_max',
] as const satisfies readonly (keyof PositionDetails)[];

/** The details that are different. The API refuses any change of them once they are fixed. */
export function getPositionChanges(position: Position, values: PositionFormOutput): Partial<PositionDetails> {
  const names = DETAIL_NAMES.filter((name) => position.can_edit || (name === 'title' && position.can_edit_title));
  return Object.fromEntries(
    names
      .filter((name) => JSON.stringify(values[name]) !== JSON.stringify(position[name]))
      .map((name) => [name, values[name]]),
  );
}

// Who can apply

const tagList = textList(30, 120);

export const rulesSchema = z
  .object({
    degrees: tagList,
    year_from: optionalNumber(1950, 2100, 0),
    year_to: optionalNumber(1950, 2100, 0),
    min_marks: optionalNumber(0, 100, 2),
    min_experience: optionalNumber(0, 60, 1),
    locations: tagList,
  })
  .refine(({ year_from: from, year_to: to }) => from === null || to === null || to >= from, {
    path: ['year_to'],
    message: 'Use the first year or a later one.',
  });
export type RulesInput = z.input<typeof rulesSchema>;
export type RulesOutput = z.output<typeof rulesSchema>;
export const rulesFields = [
  'degrees',
  'year_from',
  'year_to',
  'min_marks',
  'min_experience',
  'locations',
] as const satisfies readonly (keyof RulesInput)[];

export const toRulesInput = (rules: Rules): RulesInput => ({
  degrees: rules.degrees,
  year_from: toText(rules.year_from),
  year_to: toText(rules.year_to),
  min_marks: toText(rules.min_marks),
  min_experience: toText(rules.min_experience),
  locations: rules.locations,
});

// Skills

export const MAX_SKILLS = 20;
export const FULL_SHARE = 100;
const guideText = z.string().trim().max(1000, 'Use 1,000 characters or fewer.');

export const skillsSchema = z.object({
  skills: z
    .array(
      z.object({
        /** Empty for a new skill. */
        skill_id: z.string(),
        name: z.string().trim().min(1, 'Name the skill.').max(120, 'Use 120 characters or fewer.'),
        need: z.enum(SKILL_NEEDS),
        weight: wholeNumber(0, 100),
        reason: z.string(),
        topics: textList(10, 200),
        proof: z.enum([...PROOFS, '']),
        score_guide: z.object({ low: guideText, middle: guideText, high: guideText }),
      }),
    )
    .max(MAX_SKILLS)
    .superRefine((skills, context) => {
      const seen = new Set<string>();
      skills.forEach(({ name }, index) => {
        const key = name.toLowerCase();
        if (key && seen.has(key)) {
          context.addIssue({ code: 'custom', path: [index, 'name'], message: 'This skill is already in the list.' });
        }
        seen.add(key);
      });
    }),
});
export type SkillsInput = z.input<typeof skillsSchema>;
export type SkillsOutput = z.output<typeof skillsSchema>;

export const toSkillsInput = (skills: readonly Skill[]): SkillsInput => ({
  skills: skills.map(({ id, name, need, weight, reason, topics, proof, score_guide: { low, middle, high } }) => ({
    skill_id: id,
    name,
    need,
    weight: String(weight),
    reason,
    topics,
    proof: proof ?? '',
    score_guide: { low, middle, high },
  })),
});

export const toSkillsPayload = ({ skills }: SkillsOutput): SkillInput[] =>
  skills.map(({ skill_id, name, need, weight, topics, proof, score_guide }) => ({
    ...(skill_id && { id: skill_id }),
    name,
    need,
    weight,
    topics,
    ...(proof && { proof }),
    score_guide,
  }));

/** Whole shares that total 100: 34, 33, 33. */
export const splitEvenly = (parts: number): number[] =>
  Array.from({ length: parts }, (_, index) => Math.floor(FULL_SHARE / parts) + (index < FULL_SHARE % parts ? 1 : 0));

/** The total of shares that are still being typed. */
export const sumShares = (shares: readonly string[]) => shares.reduce((sum, share) => sum + (Number(share) || 0), 0);

// Rounds

export const MAX_ROUNDS = 4;

export const roundsSchema = z.object({
  rounds: z
    .array(
      z
        .object({
          /** Empty for a new round. */
          round_id: z.string(),
          kind: z.enum(STEP_KINDS),
          name: z.string().trim().min(1, 'Name the round.').max(120, 'Use 120 characters or fewer.'),
          reason: z.string(),
          skill_ids: z.array(z.string()),
          topics: textList(10, 200),
          minutes: wholeNumber(5, 480),
          weight: wholeNumber(0, 100),
          pass_mark: wholeNumber(0, 100),
        })
        .refine(({ kind, minutes }) => kind === 'external' || minutes <= 90, {
          path: ['minutes'],
          message: 'This round can take 90 minutes at most.',
        }),
    )
    .min(1, 'Add at least one round.')
    .max(MAX_ROUNDS),
});
export type RoundsInput = z.input<typeof roundsSchema>;
export type RoundsOutput = z.output<typeof roundsSchema>;

/** A skill that was removed in the meantime is left out, because the API refuses it. */
export const toRoundsInput = (rounds: readonly HiringStep[], skills: readonly Skill[]): RoundsInput => ({
  rounds: rounds.map((round) => ({
    round_id: round.id,
    kind: round.kind,
    name: round.name,
    reason: round.reason,
    skill_ids: skills.filter(({ id }) => round.skill_ids.includes(id)).map(({ id }) => id),
    topics: round.topics,
    minutes: String(round.minutes),
    weight: String(round.weight),
    pass_mark: String(round.pass_mark),
  })),
});

export const toRoundsPayload = ({ rounds }: RoundsOutput): RoundInput[] =>
  rounds.map(({ round_id, kind, name, skill_ids, topics, minutes, weight, pass_mark }) => ({
    ...(round_id && { id: round_id }),
    kind,
    name,
    skill_ids,
    topics,
    minutes,
    weight,
    pass_mark,
  }));

// Interviewers

export const MAX_INTERVIEWERS = INTERVIEWER_ROLES.length;

export const interviewersSchema = z.object({
  resume_percent: z.number().min(0).max(50),
  interviewers: z
    .array(
      z.object({
        /** The role that it was saved with, to find its other settings. Empty for a new one. */
        saved_role: z.string(),
        role: z.enum(INTERVIEWER_ROLES),
        section: z.string().trim().min(1, 'Name this part.').max(120, 'Use 120 characters or fewer.'),
      }),
    )
    .min(1, 'Add at least one interviewer.')
    .max(MAX_INTERVIEWERS)
    .superRefine((interviewers, context) =>
      interviewers.forEach(({ role }, index) => {
        if (interviewers.findIndex((other) => other.role === role) < index)
          context.addIssue({ code: 'custom', path: [index, 'role'], message: 'This one is already in the list.' });
      }),
    ),
});
export type InterviewersInput = z.input<typeof interviewersSchema>;

export const toInterviewersInput = ({ interviewers, resume_percent }: InterviewSetup): InterviewersInput => ({
  resume_percent,
  interviewers: interviewers.map(({ role, section }) => ({ saved_role: role, role, section })),
});

const NEW_INTERVIEWER: Omit<Interviewer, 'role' | 'section'> = {
  focus: '',
  minutes: null,
  weight: null,
  max_questions: null,
  max_follow_ups: 1,
  name: '',
  voice: null,
  tone: null,
  strictness: 'medium',
  extra_question_skill: '',
};

/** Saving replaces everything, so the settings that the screen does not show are sent back as they were. */
export function toInterviewersPayload(values: InterviewersInput, saved: InterviewSetup): InterviewSetup {
  const isSameGroup =
    values.interviewers.length === saved.interviewers.length &&
    values.interviewers.every(({ saved_role }) => saved_role);
  return {
    resume_percent: values.resume_percent,
    interviewers: values.interviewers.map(({ saved_role, role, section }) => {
      const before = saved.interviewers.find((lead) => lead.role === saved_role) ?? NEW_INTERVIEWER;
      // The weights must total 100, which they no longer do for another group. Null: the skills decide.
      return { ...before, role, section, weight: isSameGroup ? before.weight : null };
    }),
  };
}

// Reviewers

export const reviewersSchema = z.object({ user_ids: z.array(z.string()).max(200, 'Choose 200 people or fewer.') });
export type ReviewersInput = z.input<typeof reviewersSchema>;

// Which parts are finished

export const MIN_DESCRIPTION = 40;

export const hasPositionDetails = ({ title, description }: Pick<Position, 'title' | 'description'>) =>
  title.trim().length >= 2 && description.trim().length >= MIN_DESCRIPTION;

export const getActivePositions = ({ jobs }: Campaign) => jobs.filter(({ status }) => status === 'active');
