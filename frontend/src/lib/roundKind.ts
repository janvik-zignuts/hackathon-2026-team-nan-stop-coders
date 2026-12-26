/** The kinds of round a job can have. The API calls a round a "step". A job can have several of one kind. */
export type StepKind = 'test' | 'interview' | 'work_task' | 'group_discussion';

/**
 * A live call with AI people. The team offers a time for it, and the candidate joins it on the interview page. Also
 * for a stage, which is the kind of round that someone is in.
 */
export const isCall = (kind: string | null | undefined) => kind === 'interview' || kind === 'group_discussion';

/** For a title or a list. Prefer the round's own `name` when the API gives one. */
export const stepLabels: Record<StepKind, string> = {
  test: 'Online test',
  interview: 'AI interview',
  work_task: 'Work task',
  group_discussion: 'Group discussion',
};

/** For the middle of a sentence, such as "You left the work task". */
export const stepWords: Record<StepKind, string> = {
  test: 'test',
  interview: 'interview',
  work_task: 'work task',
  group_discussion: 'group discussion',
};
