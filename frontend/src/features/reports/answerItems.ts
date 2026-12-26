import { interviewerRoleLabels, type InterviewerRole } from '@/lib/interviewerRole';
import { stepLabels } from '@/lib/roundKind';

import type { AnswerRef, Answers, ProblemResult } from './types';

/** Who asked, or the kind of round without an interviewer. */
export type AnswerGroup = InterviewerRole | 'test' | 'work_task';

export const groupLabels: Record<AnswerGroup, string> = {
  ...interviewerRoleLabels,
  test: stepLabels.test,
  work_task: stepLabels.work_task,
};

export type AnswerItem = {
  /** Also the element's ID on the page. */
  id: string;
  group: AnswerGroup;
  skillId: string;
  question: string;
  /** What they said, wrote or chose. A follow-up comes after the answer to its question. */
  answers: {
    question?: string;
    /** Empty for a coding problem without code. */
    text: string;
    isCode?: boolean;
    /** Names the code. */
    title?: string;
    /** The hidden tests of this code. */
    result?: ProblemResult;
  }[];
  /** Said when there are no words to show. */
  emptyText: string;
  /** null while it is hidden, or needs a mark. */
  score: number | null;
  reason: string;
  /** Set when this try is not the one used for the score. */
  tryNumber?: number;
};

/** The element of the answer a reason or a quote is about, or undefined when it names none. */
export function getAnswerId({ attempt_id, question_id, turn_id, criterion }: AnswerRef): string | undefined {
  const part = question_id ?? turn_id ?? criterion;
  return attempt_id !== null && part !== null ? `answer-${attempt_id}-${part}` : undefined;
}

type Try = Answers['attempts'][number];

/** The code and the hidden tests of each coding problem. A problem without code can still have a result. */
function toCodeAnswers(codeAnswers: NonNullable<Try['work']>['code_answers'], results: Try['code_results']) {
  const problems = [...new Set([...codeAnswers, ...results].map(({ problem }) => problem))].sort((a, b) => a - b);
  return problems.map((problem) => {
    const result = results.find((item) => item.problem === problem);
    const name = problems.length > 1 || problem > 1 ? `Problem ${problem}` : '';
    return {
      text: codeAnswers.find((item) => item.problem === problem)?.code ?? '',
      isCode: true,
      title: [name, result?.title].filter(Boolean).join(': ') || undefined,
      result,
    };
  });
}

/** Every answer of every try in one list, in the order they were given. */
export function toAnswerItems({ attempts }: Answers): AnswerItem[] {
  return attempts.flatMap((item) => {
    const { attempt, test_answers: testAnswers, turns, not_asked: notAsked, criteria, work, code_results } = item;
    const common = attempt.counted ? {} : { tryNumber: attempt.number };
    const idOf = (part: string | number) => `answer-${attempt.id}-${part}`;
    const markOf = (mark: { score: number | null; reason: string } | null) => ({
      score: mark?.score ?? null,
      reason: mark?.reason ?? '',
    });

    const tests = testAnswers.map(({ question_id: id, skill_id: skillId, body, options, answer, mark }): AnswerItem => {
      const chosen = typeof answer?.option === 'number' ? options[answer.option] : undefined;
      const text = chosen ?? (answer?.code || answer?.text);
      return {
        ...common,
        ...markOf(mark),
        id: idOf(id),
        group: 'test',
        skillId,
        question: body,
        answers: text ? [{ text, isCode: !!answer?.code }] : [],
        emptyText: 'No answer.',
      };
    });

    const spoken = turns
      .filter(({ kind }) => kind !== 'follow_up')
      .map((turn): AnswerItem => ({
        ...common,
        ...markOf(turn.mark),
        id: idOf(turn.id),
        group: turn.asked_by,
        skillId: turn.skill_id,
        question: turn.body,
        answers: [
          ...(turn.answer ? [{ text: turn.answer }] : []),
          ...turns
            .filter(({ kind, parent_id: parentId }) => kind === 'follow_up' && parentId === turn.id)
            .map(({ body, answer }) => ({ question: body, text: answer || 'No answer.' })),
        ],
        emptyText: 'No answer.',
      }));

    const missed = notAsked.map((question): AnswerItem => ({
      ...common,
      ...markOf(null),
      id: idOf(question.question_id),
      group: question.asked_by,
      skillId: question.skill_id,
      question: question.body,
      answers: [],
      emptyText: 'Not asked, because the interview ended first. This is not a zero.',
    }));

    // The work is one answer to every line of the guide, so it is shown once, with the first.
    const handedIn = work
      ? [
          ...[work.text, work.link].filter(Boolean).map((text) => ({ text })),
          ...toCodeAnswers(work.code_answers, code_results),
          ...work.project_files.map(({ path, content }) => ({ text: content, isCode: true, title: path })),
          ...(work.files.length ? [{ text: `Files: ${work.files.map(({ filename }) => filename).join(', ')}` }] : []),
        ]
      : [];
    const tasks = criteria.map(({ criterion, skill_id: skillId, text, mark }, index): AnswerItem => ({
      ...common,
      ...markOf(mark),
      id: idOf(criterion),
      group: 'work_task',
      skillId,
      question: text,
      answers: index === 0 ? handedIn : [],
      emptyText: index === 0 ? 'Open the work on the profile.' : 'Marked on the same work as above.',
    }));

    return [...tests, ...spoken, ...missed, ...tasks];
  });
}
