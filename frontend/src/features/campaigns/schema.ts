import * as z from 'zod';

import { CODE_LANGUAGES } from '@/lib/codeLanguages';
import { isTestFile, MAX_PROJECT_LENGTH, type ProjectFile } from '@/lib/projectFiles';

import { FILE_TYPES, INTERVIEWER_ROLES, PROOFS, SKILL_NEEDS, STEP_KINDS, SUBMIT_WAYS } from './types';
import type {
  AiDiscussion,
  Campaign,
  CampaignChanges,
  CodeProblem,
  Criterion,
  DiscussionContent,
  EditableCampaign,
  HiringStep,
  Interviewer,
  InterviewSetup,
  Position,
  RoundInput,
  Rules,
  Skill,
  SkillInput,
  WorkTaskContent,
} from './types';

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

export const MAX_ROUNDS = 10;
/** How many AI people can discuss with the candidate. */
export const AI_PEOPLE = ['2', '3', '4', '5'] as const;
export const MAX_AI_TOPIC = 200;
export const MAX_AI_BACKGROUND = 1500;
/** The interview after the discussion needs at least this long. */
const MIN_INTERVIEW_MINUTES = 5;
const MAX_ROUND_MINUTES = 90;

const aiDiscussionSchema = z.object({
  topic: z
    .string()
    .trim()
    .min(1, 'Write the topic, or choose one.')
    .max(MAX_AI_TOPIC, `Use ${MAX_AI_TOPIC} characters or fewer.`),
  brief: z.string().trim().max(MAX_AI_BACKGROUND, 'Use 1,500 characters or fewer.'),
  people: z.enum(AI_PEOPLE),
  has_moderator: z.enum(['yes', 'no']),
  minutes: wholeNumber(5, 20),
  /** The time of the interview after it. No screen changes it. */
  interview_minutes: z.number(),
  share: wholeNumber(0, 50),
});
export type AiDiscussionInput = z.input<typeof aiDiscussionSchema>;
export type AiDiscussionOutput = z.output<typeof aiDiscussionSchema>;

export const NEW_AI_DISCUSSION: AiDiscussionInput = {
  topic: '',
  brief: '',
  people: '3',
  has_moderator: 'yes',
  minutes: '10',
  interview_minutes: 10,
  share: '50',
};

/** What the round takes: the discussion and the interview after it. */
export const getDiscussionRoundMinutes = ({ minutes, interview_minutes }: AiDiscussionInput | AiDiscussionOutput) =>
  Math.min((Number(minutes) || 0) + interview_minutes, MAX_ROUND_MINUTES);

const toAiDiscussionInput = (saved: AiDiscussion, roundMinutes: number): AiDiscussionInput => {
  const people = String(saved.participants.length || saved.participant_count);
  return {
    topic: saved.topic,
    brief: saved.brief,
    people: AI_PEOPLE.find((value) => value === people) ?? NEW_AI_DISCUSSION.people,
    has_moderator: saved.moderator === null ? 'no' : 'yes',
    minutes: String(saved.minutes),
    interview_minutes: Math.max(roundMinutes - saved.minutes, MIN_INTERVIEW_MINUTES),
    share: String(saved.round_weight),
  };
};

/** Null when nothing is different. The settings that the screen does not show stay as they were. */
export function getAiDiscussionChange(values: AiDiscussionOutput, saved: AiDiscussion | null): AiDiscussion | null {
  const { topic, brief, people, has_moderator, minutes, share } = values;
  const before = saved && toAiDiscussionInput(saved, minutes);
  const isSame =
    before?.topic === topic &&
    before.brief === brief &&
    before.people === people &&
    before.has_moderator === has_moderator &&
    before.minutes === String(minutes) &&
    before.share === String(share);
  if (isSame) return null;
  const { moderator, ...others } = saved ?? {};
  return {
    ...others,
    topic_source: 'fixed',
    topic_id: null,
    topic,
    brief,
    minutes,
    round_weight: share,
    participant_count: Number(people),
    // Without own settings, the API gives everyone a name, a voice and a side.
    participants: before?.people === people ? (saved?.participants ?? []) : [],
    ...(has_moderator === 'no' ? { moderator: null } : moderator ? { moderator } : {}),
  };
}

export const MAX_BRIEF = 5000;

const briefField = z.string().trim().max(MAX_BRIEF, 'Use 5,000 characters or fewer.');
const NO_BRIEF = 'Write what people have to do.';
const NO_WAY = 'Choose at least one way.';

/** The API saves how people hand it in only together with the text, so it needs both or none. */
const roundTaskSchema = z
  .object({
    /** The task is saved already, so it cannot become empty again. */
    is_written: z.boolean(),
    submit_as: z.array(z.enum(SUBMIT_WAYS)),
    file_types: z.array(z.enum(FILE_TYPES)),
    brief: briefField,
  })
  .superRefine(({ is_written, submit_as, brief }, context) => {
    if (!is_written && !submit_as.length && !brief) return;
    if (!submit_as.length) context.addIssue({ code: 'custom', path: ['submit_as'], message: NO_WAY });
    if (!brief) context.addIssue({ code: 'custom', path: ['brief'], message: NO_BRIEF });
  });
export type RoundTaskInput = z.input<typeof roundTaskSchema>;

/** Null: nothing is written yet. */
export const toRoundTaskInput = (content: WorkTaskContent | null): RoundTaskInput => ({
  is_written: !!content,
  // In the order of the screen, so that an unchanged choice compares as equal.
  submit_as: SUBMIT_WAYS.filter((way) => content?.submit_as.includes(way)),
  file_types: FILE_TYPES.filter((type) => content?.file_types.includes(type)),
  brief: content?.brief ?? '',
});

export const roundsSchema = z.object({
  rounds: z
    .array(
      z.object({
        /** Empty for a new round. */
        round_id: z.string(),
        kind: z.enum(STEP_KINDS),
        name: z.string().trim().min(1, 'Name the round.').max(120, 'Use 120 characters or fewer.'),
        reason: z.string(),
        skill_ids: z.array(z.string()),
        topics: textList(10, 200),
        minutes: wholeNumber(5, MAX_ROUND_MINUTES),
        weight: wholeNumber(0, 100),
        pass_mark: wholeNumber(0, 100),
        /** Only in an `interview` that starts with a discussion with AI people. */
        discussion: aiDiscussionSchema.nullable(),
        /** Only in a `work_task`. */
        task: roundTaskSchema.nullable(),
      }),
    )
    .min(1, 'Add at least one round.')
    .max(MAX_ROUNDS),
});
export type RoundsInput = z.input<typeof roundsSchema>;
export type RoundsOutput = z.output<typeof roundsSchema>;

/**
 * A skill that was removed in the meantime is left out, because the API refuses it. `tasks` has the saved work task
 * of each round, in the same order.
 */
export const toRoundsInput = (
  rounds: readonly HiringStep[],
  skills: readonly Skill[],
  tasks: readonly (WorkTaskContent | null)[],
): RoundsInput => ({
  rounds: rounds.map((round, index) => ({
    round_id: round.id,
    kind: round.kind,
    name: round.name,
    reason: round.reason,
    skill_ids: skills.filter(({ id }) => round.skill_ids.includes(id)).map(({ id }) => id),
    topics: round.topics,
    minutes: String(round.minutes),
    weight: String(round.weight),
    pass_mark: String(round.pass_mark),
    discussion: round.interview_setup?.group_discussion
      ? toAiDiscussionInput(round.interview_setup.group_discussion, round.minutes)
      : null,
    task: round.kind === 'work_task' ? toRoundTaskInput(tasks[index] ?? null) : null,
  })),
});

/**
 * Nobody chooses skills for a group discussion. But the API needs them for the short interview after it, so this
 * takes the one that counts most, and also every required skill when there is no other round to check them.
 */
export function addDiscussionSkills<T extends { discussion: unknown; skill_ids: string[] }>(
  rounds: readonly T[],
  skills: readonly Skill[],
): T[] {
  const isOnlyDiscussion = rounds.every(({ discussion }) => discussion);
  const needed = isOnlyDiscussion ? skills.filter(({ need }) => need === 'required').map(({ id }) => id) : [];
  const [top] = skills.toSorted((a, b) => b.weight - a.weight);
  return rounds.map((round) => {
    if (!round.discussion) return round;
    const chosen = [...new Set([...round.skill_ids, ...needed])];
    return { ...round, skill_ids: chosen.length || !top ? chosen : [top.id] };
  });
}

export const toRoundsPayload = ({ rounds }: RoundsOutput): RoundInput[] =>
  rounds.map(({ round_id, kind, name, skill_ids, topics, minutes, weight, pass_mark, discussion }) => ({
    ...(round_id && { id: round_id }),
    kind,
    name,
    skill_ids,
    topics,
    minutes: discussion ? getDiscussionRoundMinutes(discussion) : minutes,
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
    ...saved,
    resume_percent: values.resume_percent,
    interviewers: values.interviewers.map(({ saved_role, role, section }) => {
      const before = saved.interviewers.find((lead) => lead.role === saved_role) ?? NEW_INTERVIEWER;
      // The weights must total 100, which they no longer do for another group. Null: the skills decide.
      return { ...before, role, section, weight: isSameGroup ? before.weight : null };
    }),
  };
}

// Scoring guide of a round without questions

export const MAX_CRITERIA = 10;

const criteriaField = z
  .array(
    z.object({
      skill_id: z.string().min(1, 'Choose a skill.'),
      text: z.string().trim().min(1, 'Write what to look for.').max(500, 'Use 500 characters or fewer.'),
      marks: wholeNumber(1, 100),
      by_tests: z.boolean(),
      problem: z.number().nullable(),
    }),
  )
  .max(MAX_CRITERIA);
export type CriteriaInput = { criteria: z.input<typeof criteriaField> };

/** A skill that was removed in the meantime has to be chosen again. */
const toCriteriaInput = (criteria: readonly Criterion[], skills: readonly Skill[]): CriteriaInput['criteria'] =>
  criteria.map(({ skill_id, text, marks, by_tests, problem }) => ({
    skill_id: skills.some(({ id }) => id === skill_id) ? skill_id : '',
    text,
    marks: String(marks),
    by_tests,
    problem,
  }));

// Work task

export const MAX_TASK_FILES = 5;

// questions/constants.py, questions/schemas.py and rounds/schemas.py
export const MAX_CODE_PROBLEMS = 3;
export const MAX_PROBLEM_TITLE = 200;
export const MAX_PROBLEM_TEXT = 5000;
export const MAX_STARTER = 10_000;
export const MAX_TEST_TEXT = 5000;
export const MAX_SAMPLE_TESTS = 5;
export const MAX_HIDDEN_TESTS = 20;

const codeTestsField = z.array(z.object({ input: z.string(), output: z.string() }));
const filesField = z.array(z.object({ path: z.string(), content: z.string() }));

const workTaskObject = z.object({
  brief: briefField.min(1, NO_BRIEF),
  attachments: z
    .array(z.object({ id: z.string(), filename: z.string(), mime_type: z.string(), size: z.number() }))
    .max(MAX_TASK_FILES),
  submit_as: z.array(z.enum(SUBMIT_WAYS)).min(1, NO_WAY),
  file_types: z.array(z.enum(FILE_TYPES)),
  code_tasks: z.array(
    z.object({
      title: z.string().trim(),
      description: z.string().trim(),
      languages: z.array(z.enum(CODE_LANGUAGES)),
      // Also of a language that is not chosen now, so that choosing it again brings its code back.
      starter: z.object({ python: z.string(), javascript: z.string(), java: z.string(), cpp: z.string() }),
      sample_tests: codeTestsField,
      hidden_tests: codeTestsField,
    }),
  ),
  /** Null: no kit is chosen yet. */
  project: z
    .object({ kit: z.string(), starter_files: filesField, hidden_tests: filesField, solution: filesField })
    .nullable(),
  criteria: criteriaField,
});

type Report = (path: (string | number)[], message: string) => void;
const tooLong = (max: number) => `Use ${max.toLocaleString('en')} characters or fewer.`;

function checkCodeProblem(problem: z.output<typeof workTaskObject>['code_tasks'][number], report: Report) {
  const { title, description, languages, starter } = problem;
  if (title.length > MAX_PROBLEM_TITLE) report(['title'], tooLong(MAX_PROBLEM_TITLE));
  if (description.length > MAX_PROBLEM_TEXT) report(['description'], tooLong(MAX_PROBLEM_TEXT));
  if (!languages.length) report(['languages'], 'Choose at least one language.');
  for (const language of languages) {
    if (starter[language].length > MAX_STARTER) report(['starter', language], tooLong(MAX_STARTER));
  }
  for (const list of ['sample_tests', 'hidden_tests'] as const) {
    problem[list].forEach((test, index) => {
      for (const part of ['input', 'output'] as const) {
        if (test[part].length > MAX_TEST_TEXT) report([list, index, part], tooLong(MAX_TEST_TEXT));
      }
    });
  }
}

function checkProject(project: NonNullable<z.output<typeof workTaskObject>['project']>, report: Report) {
  for (const list of ['starter_files', 'hidden_tests', 'solution'] as const) {
    const length = project[list].reduce((sum, { content }) => sum + content.length, 0);
    if (length > MAX_PROJECT_LENGTH) report([list], 'The files are too large together. Please make them smaller.');
  }
  const { hidden_tests, kit } = project;
  if (hidden_tests.length && !hidden_tests.some(({ path }) => isTestFile(path, kit))) {
    report(['hidden_tests'], 'Add at least one test file with a name that fits the kit.');
  }
}

/** The form keeps what was written for a way that is not chosen any more, so only the chosen ways are checked. */
export const workTaskSchema = workTaskObject.superRefine(({ submit_as, code_tasks, project }, context) => {
  const reportIn =
    (start: (string | number)[]): Report =>
    (path, message) =>
      context.addIssue({ code: 'custom', path: [...start, ...path], message });
  if (submit_as.includes('code')) {
    code_tasks.forEach((problem, index) => checkCodeProblem(problem, reportIn(['code_tasks', index])));
  }
  if (submit_as.includes('project') && project) checkProject(project, reportIn(['project']));
});
export type WorkTaskInput = z.input<typeof workTaskSchema>;
export type WorkTaskOutput = z.output<typeof workTaskSchema>;

export type CodeProblemInput = WorkTaskInput['code_tasks'][number];
export type ProjectInput = NonNullable<WorkTaskInput['project']>;

const toCodeProblemInput = (problem: CodeProblem | null): CodeProblemInput => ({
  title: problem?.title ?? '',
  description: problem?.description ?? '',
  languages: CODE_LANGUAGES.filter((language) => !problem || problem.starter[language] !== undefined),
  starter: {
    python: problem?.starter.python ?? '',
    javascript: problem?.starter.javascript ?? '',
    java: problem?.starter.java ?? '',
    cpp: problem?.starter.cpp ?? '',
  },
  sample_tests: (problem?.sample_tests ?? []).map(({ input, output }) => ({ input, output })),
  hidden_tests: (problem?.hidden_tests ?? []).map(({ input, output }) => ({ input, output })),
});
export const newCodeProblem = () => toCodeProblemInput(null);

/** The smallest program that each kit starts. The rules of the kits are in the backend's projects/constants.py. */
const FIRST_FILES: Record<string, ProjectFile> = {
  frontend: {
    path: 'src/App.jsx',
    content: 'export default function App() {\n  return <h1>Start here</h1>;\n}\n',
  },
  node: {
    path: 'app.js',
    content:
      "import express from 'express';\n\nconst app = express();\napp.use(express.json());\n\napp.get('/', (request, response) => {\n  response.json({ message: 'Start here' });\n});\n\nexport default app;\n",
  },
  python: {
    path: 'main.py',
    content:
      'from fastapi import FastAPI\n\napp = FastAPI()\n\n\n@app.get("/")\ndef read_root():\n    return {"message": "Start here"}\n',
  },
};
export const newProject = (kit: string): ProjectInput => ({
  kit,
  starter_files: FIRST_FILES[kit] ? [{ ...FIRST_FILES[kit] }] : [],
  hidden_tests: [],
  solution: [],
});

const toFiles = (files: readonly ProjectFile[]) => files.map(({ path, content }) => ({ path, content }));
/** Rows left empty are not saved. */
const toTests = (tests: CodeProblemInput['hidden_tests']) =>
  tests.filter(({ input, output }) => input.trim() || output.trim());

/** Whether something is run after submitting, so that a line of the scoring guide can use it. */
export const hasHiddenTests = ({
  submit_as,
  code_tasks,
  project,
}: Pick<WorkTaskInput, 'submit_as' | 'code_tasks' | 'project'>) =>
  (submit_as.includes('code') && code_tasks.some(({ hidden_tests }) => toTests(hidden_tests).length > 0)) ||
  (submit_as.includes('project') && !!project?.hidden_tests.length);

/** Null: nothing is written yet. */
export const toWorkTaskInput = (content: WorkTaskContent | null, skills: readonly Skill[]): WorkTaskInput => ({
  brief: content?.brief ?? '',
  attachments: (content?.attachments ?? []).map(({ id, filename, mime_type, size }) => ({
    id,
    filename,
    mime_type,
    size,
  })),
  // In the order of the screen, so that an unchanged choice compares as equal.
  submit_as: SUBMIT_WAYS.filter((way) => (content?.submit_as ?? ['text']).includes(way)),
  file_types: FILE_TYPES.filter((type) => content?.file_types.includes(type)),
  code_tasks: (content?.code_tasks ?? []).map(toCodeProblemInput),
  project: content?.project
    ? {
        kit: content.project.kit,
        starter_files: toFiles(content.project.starter_files),
        hidden_tests: toFiles(content.project.hidden_tests),
        solution: toFiles(content.project.solution),
      }
    : null,
  criteria: toCriteriaInput(content?.criteria ?? [], skills),
});

/** Saving replaces everything. Only what belongs to the chosen ways is sent. */
export function toWorkTaskContent(values: WorkTaskOutput): WorkTaskContent {
  const { submit_as, file_types, code_tasks, project, criteria } = values;
  const problems = submit_as.includes('code') ? code_tasks : [];
  const hasTests = hasHiddenTests(values);
  return {
    ...values,
    kind: 'work_task',
    file_types: submit_as.includes('file') ? file_types : [],
    code_tasks: problems.map(({ languages, starter, sample_tests, hidden_tests, ...words }) => ({
      ...words,
      starter: Object.fromEntries(
        CODE_LANGUAGES.filter((language) => languages.includes(language)).map((language) => [
          language,
          starter[language],
        ]),
      ),
      sample_tests: toTests(sample_tests),
      hidden_tests: toTests(hidden_tests),
    })),
    // The server sets the last two itself.
    project: submit_as.includes('project') && project ? { ...project, test_count: null, check_problems: [] } : null,
    // Without hidden tests, nothing but AI and people can give the marks.
    criteria: criteria.map(({ by_tests, problem, ...line }) => ({
      ...line,
      by_tests: hasTests && by_tests,
      problem: hasTests && problems.length && by_tests ? problem : null,
    })),
  };
}

/**
 * The whole task with what was changed in Rounds, or null when nothing is different. Everything else stays as it was
 * saved, except what belongs to a way that is not chosen any more.
 */
export function getRoundTaskChange(
  task: RoundTaskInput | null,
  saved: WorkTaskContent | null,
  skills: readonly Skill[],
): WorkTaskContent | null {
  if (!task?.submit_as.length) return null;
  const { submit_as, brief } = task;
  const file_types = submit_as.includes('file') ? task.file_types : [];
  const before = toRoundTaskInput(saved);
  const isSame =
    before.brief === brief &&
    before.submit_as.join() === submit_as.join() &&
    before.file_types.join() === file_types.join();
  if (isSame) return null;
  return toWorkTaskContent({
    ...toWorkTaskInput(saved, skills),
    submit_as,
    file_types,
    brief,
    // The API refuses a line with a skill that was removed in the meantime.
    criteria: (saved?.criteria ?? []).filter(({ skill_id }) => skills.some(({ id }) => id === skill_id)),
  });
}

// Group discussion

export const MAX_DISCUSSION_TOPIC = 500;
export const MAX_BACKGROUND = 5000;
const MIN_GROUP = 3;
const MAX_GROUP = 12;

const groupSizes = z.object({ min_people: z.number(), max_people: z.number() });

export const discussionSchema = z
  .object({
    topic: z
      .string()
      .trim()
      .min(1, 'Write the topic, or choose one.')
      .max(MAX_DISCUSSION_TOPIC, 'Use 500 characters or fewer.'),
    background: z
      .string()
      .trim()
      .min(1, 'Write what everyone reads first.')
      .max(MAX_BACKGROUND, 'Use 5,000 characters or fewer.'),
    min_people: wholeNumber(MIN_GROUP, MAX_GROUP),
    max_people: wholeNumber(MIN_GROUP, MAX_GROUP),
    criteria: criteriaField,
  })
  .refine(({ min_people, max_people }) => max_people >= min_people, {
    path: ['max_people'],
    error: 'The largest group cannot be smaller than the smallest group.',
    // Also while another field has a mistake, as long as both sizes are right.
    when: ({ value }) => groupSizes.safeParse(value).success,
  });
export type DiscussionInput = z.input<typeof discussionSchema>;
export type DiscussionOutput = z.output<typeof discussionSchema>;

/** Null: nothing is written yet. */
export const toDiscussionInput = (content: DiscussionContent | null, skills: readonly Skill[]): DiscussionInput => ({
  topic: content?.topic ?? '',
  background: content?.background ?? '',
  min_people: String(content?.min_people ?? 4),
  max_people: String(content?.max_people ?? 8),
  criteria: toCriteriaInput(content?.criteria ?? [], skills),
});

export const toDiscussionContent = (values: DiscussionOutput): DiscussionContent => ({
  ...values,
  kind: 'group_discussion',
});

// Reviewers

export const reviewersSchema = z.object({ user_ids: z.array(z.string()).max(200, 'Choose 200 people or fewer.') });
export type ReviewersInput = z.input<typeof reviewersSchema>;

// Which parts are finished

export const MIN_DESCRIPTION = 40;

export const hasPositionDetails = ({ title, description }: Pick<Position, 'title' | 'description'>) =>
  title.trim().length >= 2 && description.trim().length >= MIN_DESCRIPTION;

export const getActivePositions = ({ jobs }: Campaign) => jobs.filter(({ status }) => status === 'active');
