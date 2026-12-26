import { ApiError } from '@/lib/api/errors';

import type { CodeLanguage, HelpType, InterviewerRole, RunResult, WarningType } from './types';

export const languageNames: Record<CodeLanguage, string> = {
  python: 'Python',
  javascript: 'JavaScript',
  java: 'Java',
  cpp: 'C++',
};

export const runStatusLabels: Record<RunResult['results'][number]['status'], string> = {
  passed: 'Passed',
  wrong_output: 'Wrong output',
  too_slow: 'Too slow, or it used too much memory',
  crashed: 'The program stopped with an error',
  finished: 'Finished',
};

export const helpLabels: Record<HelpType, string> = {
  extra_time: 'I need more time',
  text_only: 'I want to answer by text only',
  fewer_checks: 'I need the camera checks off',
  human_interview: 'I want to talk to a person, not to AI',
  no_agreement: 'I do not agree to the checks',
  other: 'Something else',
};

export const warningLabels: Record<WarningType, string> = {
  left_screen: 'You left the page',
  other_window: 'You used another window',
  closed_full_screen: 'You closed full screen',
  copied: 'You tried to copy text',
  pasted: 'You tried to paste text',
  no_face: 'The camera saw no face',
  many_faces: 'The camera saw more than one face',
};

export const interviewers: Record<InterviewerRole, { name: string; role: string }> = {
  hr: { name: 'Anaya', role: 'HR interviewer' },
  domain: { name: 'Kabir', role: 'Field expert' },
  manager: { name: 'Ritu', role: 'Management' },
  technical: { name: 'Kabir', role: 'Technical interviewer' },
  culture: { name: 'Anaya', role: 'Culture interviewer' },
};

export const errorText = (error: unknown) =>
  error instanceof ApiError ? error.message : 'Something went wrong. Please try again.';
